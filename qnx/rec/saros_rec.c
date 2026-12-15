/*
 * saros-rec: SAROS v0.2 recorder for QNX 8.0. A SEPARATE process, at a LOWER priority than saros-ctrl.
 *
 * 1. Creates the shared-memory object (shm_open O_CREAT|O_EXCL, ftruncate, mmap MAP_SHARED) holding the SPSC ring
 *    (common/saros_ring.h), and a public pulse channel with _NTO_CHF_FIXED_PRIORITY (so pulses never change its
 *    priority). Publishes pid, chid and priority in the ring header, then sets ready.
 * 2. saros-ctrl (-R <name>) attaches, pushes one record per action (never blocking) and sends a MsgSendPulse
 *    notification. A periodic timer pulse (-t poll_ms) also wakes the recorder, so a lost notification only
 *    delays a drain, never loses a record.
 * 3. On each pulse: drain the ring, check every record (magic, version, CRC-32), check sequence numbers
 *    (gaps must equal the producer's dropped_full count), write records to the output file with stdio
 *    (all file I/O happens here, never in the controller).
 * 4. Stops when the controller sets producer_done (after a final drain), on SIGINT/SIGTERM, if no producer
 *    attaches within -w seconds, or if the attached producer goes idle for -i seconds. Writes the trailer
 *    (all counters + CRC-32 of the whole file), fsyncs, prints a key=value summary with integrity=PASS|FAIL.
 *
 * QNX APIs (verified against SDP 8.0 headers/docs, evidence/v0.2/step1_api/): shm_open, ftruncate, mmap,
 * munmap, shm_unlink, ChannelCreate(_NTO_CHF_FIXED_PRIORITY), ConnectAttach(_NTO_SIDE_CHANNEL), SIGEV_PULSE_INIT,
 * timer_create/timer_settime, MsgReceivePulse, pthread_setschedparam/getschedparam(sched_curpriority).
 *
 * Usage: saros-rec [-n shm_name=/saros_ring] -o out_file [-c capacity=1024] [-P prio=20 (1..49)]
 *                  [-t poll_ms=20] [-w wait_s=120] [-i idle_s=10]
 * Exit codes: 0 stopped normally and integrity PASS, 1 setup/runtime error, 2 usage, 4 integrity FAIL.
 */
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <sched.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/neutrino.h>
#include <sys/siginfo.h>
#include <time.h>
#include <unistd.h>
#include "../common/saros_ring.h"

#define PULSE_CODE_TIMER (_PULSE_CODE_MINAVAIL + 1)
#define PULSE_CODE_NOTIFY (_PULSE_CODE_MINAVAIL + 2) /* must match saros-ctrl */
#define CTRL_PRIO 50

static volatile sig_atomic_t g_stop = 0;
static void on_signal(int sig)
{
    (void)sig;
    g_stop = 1;
}

typedef struct {
    const char *name, *out;
    long cap, prio, poll_ms, wait_s, idle_s;
} rcfg_t;

static uint64_t now_ns(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000000000ull + (uint64_t)ts.tv_nsec;
}

static int parse_long(const char *s, long lo, long hi, long *out)
{
    char *end = NULL;
    errno = 0;
    long v = strtol(s, &end, 10);
    if (errno || !end || *end || v < lo || v > hi) return -1;
    *out = v;
    return 0;
}

static int parse_args(int argc, char **argv, rcfg_t *c)
{
    c->name = "/saros_ring";
    c->out = NULL;
    c->cap = SAROS_RING_DEFAULT_CAP;
    c->prio = 20;
    c->poll_ms = 20;
    c->wait_s = 120;
    c->idle_s = 10;
    int opt;
    while ((opt = getopt(argc, argv, "n:o:c:P:t:w:i:h")) != -1) {
        switch (opt) {
        case 'n': c->name = optarg; break;
        case 'o': c->out = optarg; break;
        case 'c': if (parse_long(optarg, 2, SAROS_RING_MAX_CAP, &c->cap) || saros_ring_bytes((uint32_t)c->cap) == 0) return -1; break;
        case 'P': if (parse_long(optarg, 1, CTRL_PRIO - 1, &c->prio)) return -1; break; /* always below the controller */
        case 't': if (parse_long(optarg, 1, 1000, &c->poll_ms)) return -1; break;
        case 'w': if (parse_long(optarg, 1, 86400, &c->wait_s)) return -1; break;
        case 'i': if (parse_long(optarg, 1, 3600, &c->idle_s)) return -1; break;
        default: return -1;
        }
    }
    return (optind == argc && c->out && c->name[0] == '/') ? 0 : -1;
}

typedef struct {
    FILE *f;
    uint32_t crc;
    uint64_t write_errors;
} out_t;

static void out_write(out_t *o, const void *p, size_t n)
{
    if (fwrite(p, 1, n, o->f) != n) o->write_errors++;
    o->crc = saros_crc32_cont(o->crc, p, n);
}

int main(int argc, char **argv)
{
    rcfg_t cfg;
    if (parse_args(argc, argv, &cfg) != 0) {
        fprintf(stderr, "usage: saros-rec [-n /shm_name] -o out_file [-c capacity pow2] [-P prio 1..%d] [-t poll_ms] "
                        "[-w wait_s] [-i idle_s]\n", CTRL_PRIO - 1);
        return 2;
    }
    saros_crc32_init();
    struct sigaction sa;
    memset(&sa, 0, sizeof sa);
    sa.sa_handler = on_signal;
    sigemptyset(&sa.sa_mask);
    if (sigaction(SIGINT, &sa, NULL) != 0 || sigaction(SIGTERM, &sa, NULL) != 0) {
        perror("saros-rec: sigaction");
        return 1;
    }
    struct sched_param sp;
    memset(&sp, 0, sizeof sp);
    sp.sched_priority = (int)cfg.prio;
    int rc = pthread_setschedparam(pthread_self(), SCHED_FIFO, &sp);
    if (rc != 0) {
        fprintf(stderr, "saros-rec: pthread_setschedparam(SCHED_FIFO, %ld): %s\n", cfg.prio, strerror(rc));
        return 1;
    }
    /* output file first (exclusive create): fail before creating shared state */
    FILE *f = fopen(cfg.out, "wx");
    if (!f) {
        fprintf(stderr, "saros-rec: cannot create %s: %s\n", cfg.out, strerror(errno));
        return 1;
    }
    static char fbuf[1 << 16];
    setvbuf(f, fbuf, _IOFBF, sizeof fbuf);
    out_t o = {f, 0u, 0};
    /* shared memory ring */
    const size_t bytes = saros_ring_bytes((uint32_t)cfg.cap);
    int fd = shm_open(cfg.name, O_RDWR | O_CREAT | O_EXCL, 0600);
    if (fd < 0) {
        fprintf(stderr, "saros-rec: shm_open(%s, O_CREAT|O_EXCL): %s%s\n", cfg.name, strerror(errno),
                errno == EEXIST ? " (stale object from an earlier run? remove /dev/shmem/<name>)" : "");
        fclose(f);
        return 1;
    }
    if (ftruncate(fd, (off_t)bytes) != 0) {
        perror("saros-rec: ftruncate");
        close(fd);
        shm_unlink(cfg.name);
        fclose(f);
        return 1;
    }
    void *m = mmap(NULL, bytes, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    close(fd);
    if (m == MAP_FAILED) {
        perror("saros-rec: mmap");
        shm_unlink(cfg.name);
        fclose(f);
        return 1;
    }
    saros_ring_t *ring = (saros_ring_t *)m;
    if (saros_ring_init(ring, bytes, (uint32_t)cfg.cap) != SAROS_RING_OK) {
        fprintf(stderr, "saros-rec: ring init failed\n");
        munmap(m, bytes);
        shm_unlink(cfg.name);
        fclose(f);
        return 1;
    }
    /* public channel (the controller is another process); fixed priority: pulses do not change ours */
    int chid = ChannelCreate(_NTO_CHF_FIXED_PRIORITY);
    int coid = chid >= 0 ? ConnectAttach(0, 0, chid, _NTO_SIDE_CHANNEL, 0) : -1;
    struct sigevent ev;
    memset(&ev, 0, sizeof ev);
    timer_t tid;
    int timer_ok = 0;
    if (coid >= 0) {
        SIGEV_PULSE_INIT(&ev, coid, (int)cfg.prio, PULSE_CODE_TIMER, 0);
        if (timer_create(CLOCK_MONOTONIC, &ev, &tid) == 0) {
            struct itimerspec its;
            memset(&its, 0, sizeof its);
            its.it_value.tv_sec = cfg.poll_ms / 1000;
            its.it_value.tv_nsec = (cfg.poll_ms % 1000) * 1000000L;
            its.it_interval = its.it_value;
            timer_ok = timer_settime(tid, 0, &its, NULL) == 0;
            if (!timer_ok) timer_delete(tid);
        }
    }
    if (chid < 0 || coid < 0 || !timer_ok) {
        fprintf(stderr, "saros-rec: channel/timer setup failed: %s\n", strerror(errno));
        if (coid >= 0) ConnectDetach(coid);
        if (chid >= 0) ChannelDestroy(chid);
        munmap(m, bytes);
        shm_unlink(cfg.name);
        fclose(f);
        return 1;
    }
    saros_recfile_hdr_t hdr;
    memset(&hdr, 0, sizeof hdr);
    memcpy(hdr.magic, "SRRF", 4);
    hdr.version = 1;
    hdr.rec_size = (uint32_t)sizeof(saros_rec_t);
    hdr.capacity = (uint32_t)cfg.cap;
    hdr.rec_prio = (uint32_t)cfg.prio;
    hdr.poll_ms = (uint32_t)cfg.poll_ms;
    hdr.start_ns = now_ns();
    out_write(&o, &hdr, sizeof hdr);
    saros_ring_set_ready(ring, (int32_t)getpid(), chid, (int32_t)cfg.prio);
    printf("saros-rec: ready shm=%s bytes=%zu capacity=%ld record=%zu pid=%d chid=%d SCHED_FIFO prio=%ld poll_ms=%ld out=%s\n",
           cfg.name, bytes, cfg.cap, sizeof(saros_rec_t), (int)getpid(), chid, cfg.prio, cfg.poll_ms, cfg.out);
    fflush(stdout);

    uint64_t written = 0, bad = 0, gaps = 0, order = 0, expected = 0, pulses_notify = 0, pulses_timer = 0;
    uint64_t max_batch = 0, prio_checks = 0, prio_bad = 0, wrong_pulse = 0;
    int cur_min = 1000, cur_max = -1;
    const uint64_t t_start = now_ns();
    uint64_t last_activity = t_start, last_attempts = 0;
    const char *why = "signal";
    for (;;) {
        struct _pulse p;
        if (MsgReceivePulse(chid, &p, sizeof p, NULL) == -1) {
            if (errno == EINTR) {
                if (g_stop) break;
                continue;
            }
            perror("saros-rec: MsgReceivePulse");
            why = "error";
            break;
        }
        if (p.code == PULSE_CODE_NOTIFY) pulses_notify++;
        else if (p.code == PULSE_CODE_TIMER) pulses_timer++;
        else wrong_pulse++;
        struct sched_param q;
        int pol;
        if (pthread_getschedparam(pthread_self(), &pol, &q) == 0) {
            prio_checks++;
            if (pol != SCHED_FIFO || q.sched_curpriority != cfg.prio || q.sched_curpriority >= CTRL_PRIO) prio_bad++;
            if (q.sched_curpriority < cur_min) cur_min = q.sched_curpriority;
            if (q.sched_curpriority > cur_max) cur_max = q.sched_curpriority;
        }
        /* read done BEFORE draining: anything published before done is drained in this pass */
        const uint32_t done = atomic_load_explicit(&ring->producer_done, memory_order_acquire);
        uint64_t batch = 0;
        saros_rec_t r;
        int prc;
        while ((prc = saros_ring_pop(ring, &r)) != SAROS_RING_EMPTY) {
            batch++;
            if (prc == SAROS_RING_BADREC) {
                bad++; /* not written: its sequence number cannot be trusted */
                continue;
            }
            if (r.seq < expected) order++;
            else {
                gaps += r.seq - expected;
                expected = r.seq + 1;
            }
            out_write(&o, &r, sizeof r);
            written++;
        }
        if (batch > max_batch) max_batch = batch;
        const uint64_t t = now_ns();
        const uint64_t att = atomic_load_explicit(&ring->attempts, memory_order_relaxed);
        if (att != last_attempts || batch) {
            last_attempts = att;
            last_activity = t;
        }
        if (done) {
            why = "producer_done";
            break;
        }
        if (g_stop) break;
        const uint32_t attached = atomic_load_explicit(&ring->producer_attached, memory_order_acquire);
        if (!attached && t - t_start > (uint64_t)cfg.wait_s * 1000000000ull) {
            why = "no_producer";
            break;
        }
        if (attached && t - last_activity > (uint64_t)cfg.idle_s * 1000000000ull) {
            why = "producer_idle";
            break;
        }
    }
    timer_delete(tid);
    const uint64_t attempts = atomic_load_explicit(&ring->attempts, memory_order_acquire);
    if (attempts > expected) gaps += attempts - expected; /* records dropped after the last one received */
    saros_recfile_trl_t trl;
    memset(&trl, 0, sizeof trl);
    memcpy(trl.magic, "SRRT", 4);
    trl.version = 1;
    trl.records_written = written;
    trl.bad_records = bad;
    trl.seq_gaps = gaps;
    trl.order_errors = order;
    trl.attempts = attempts;
    trl.dropped_full = atomic_load_explicit(&ring->dropped_full, memory_order_relaxed);
    trl.notify_ok = atomic_load_explicit(&ring->notify_ok, memory_order_relaxed);
    trl.notify_fail = atomic_load_explicit(&ring->notify_fail, memory_order_relaxed);
    trl.pair_errors = atomic_load_explicit(&ring->pair_errors, memory_order_relaxed);
    trl.final_actions = atomic_load_explicit(&ring->final_actions, memory_order_relaxed);
    trl.pulses_notify = pulses_notify;
    trl.pulses_timer = pulses_timer;
    trl.max_batch = max_batch;
    trl.producer_done = atomic_load_explicit(&ring->producer_done, memory_order_acquire);
    trl.write_errors = o.write_errors;
    out_write(&o, &trl, offsetof(saros_recfile_trl_t, file_crc32));
    trl.file_crc32 = o.crc;
    if (fwrite(&trl.file_crc32, 1, sizeof trl.file_crc32, f) != sizeof trl.file_crc32) o.write_errors++;
    int sync_ok = fflush(f) == 0 && fsync(fileno(f)) == 0;
    if (fclose(f) != 0) sync_ok = 0;
    /* integrity: every attempt is either written or counted as dropped, nothing corrupt or out of order */
    const int pass = bad == 0 && order == 0 && gaps == trl.dropped_full && written + trl.dropped_full == attempts &&
                     o.write_errors == 0 && sync_ok && trl.producer_done == 1 &&
                     attempts + trl.pair_errors == trl.final_actions && prio_bad == 0;
    printf("saros-rec summary: stop=%s out=%s\n", why, cfg.out);
    printf("  rec_written=%llu rec_bad=%llu rec_seq_gaps=%llu rec_order_errors=%llu rec_attempts=%llu "
           "rec_dropped_full=%llu rec_pair_errors=%llu ctrl_final_actions=%llu producer_done=%u\n",
           (unsigned long long)written, (unsigned long long)bad, (unsigned long long)gaps, (unsigned long long)order,
           (unsigned long long)attempts, (unsigned long long)trl.dropped_full, (unsigned long long)trl.pair_errors,
           (unsigned long long)trl.final_actions, trl.producer_done);
    printf("  notify_ok=%llu notify_fail=%llu pulses_notify_rx=%llu pulses_timer_rx=%llu wrong_pulse=%llu max_batch=%llu "
           "write_errors=%llu fsync_ok=%d file_crc32=%08x file_bytes=%llu\n",
           (unsigned long long)trl.notify_ok, (unsigned long long)trl.notify_fail, (unsigned long long)pulses_notify,
           (unsigned long long)pulses_timer, (unsigned long long)wrong_pulse, (unsigned long long)max_batch,
           (unsigned long long)o.write_errors, sync_ok, trl.file_crc32,
           (unsigned long long)(sizeof hdr + written * sizeof(saros_rec_t) + sizeof trl));
    printf("  rec_priority: policy=SCHED_FIFO expected=%ld checks=%llu mismatches=%llu current_min=%d current_max=%d "
           "(controller %d)\n",
           cfg.prio, (unsigned long long)prio_checks, (unsigned long long)prio_bad, cur_min, cur_max, CTRL_PRIO);
    printf("  integrity=%s\n", pass ? "PASS" : "FAIL");
    fflush(stdout);
    ConnectDetach(coid);
    ChannelDestroy(chid);
    munmap(m, bytes);
    shm_unlink(cfg.name);
    if (strcmp(why, "error") == 0) return 1;
    return pass ? 0 : 4;
}

/*
 * saros-ctrl: SAROS fixed-rate robot controller for QNX 8.0.
 *
 * Scripted targets originate on the host (SRST.target). saros-ctrl validates and clamps them with the
 * shared command filter (common/saros_clamp.c) and sends the result as SRCM (common/saros_wire.c).
 *
 * Each cycle (periodic CLOCK_MONOTONIC timer -> pulse -> MsgReceivePulse, SCHED_FIFO priority 50):
 *   1. timestamp t_cycle_ns; lateness vs. the ideal schedule t0 + k*period -> loop_overrun_us
 *   2. drain all pending UDP datagrams (non-blocking); accept only valid SRST from the configured
 *      host:port; keep the newest by sim_step; count bad / foreign packets
 *   3. no new state this cycle -> reuse the last one, missed_state_total++
 *   4. no valid state yet, or initial state not finite -> send HELLO (no action)
 *   5. first valid state -> initialise the filter hold from its q (all six finite; clamped to limits)
 *   6. action = saros_filter_apply(target): any non-finite target value -> whole vector rejected,
 *      last valid command held, rejection counter++. A final finiteness check guards every send.
 *   7. send SRCM {cycle, echo_sim_step, t_cycle_ns, loop_overrun_us, missed_state_total, cmd}
 * On duration end or SIGINT/SIGTERM: send SRCM SHUTDOWN (no action), print an exit summary.
 * Timing numbers printed by this program under QEMU are software emulation, not real-time measurements.
 *
 * QNX APIs used (verified against SDP 8.0 headers and run in the guest, evidence/v0.1/api_verification.md):
 *   ChannelCreate, ConnectAttach(_NTO_SIDE_CHANNEL), SIGEV_PULSE_INIT, timer_create(CLOCK_MONOTONIC),
 *   timer_settime, MsgReceivePulse, pthread_setschedparam(SCHED_FIFO), clock_gettime,
 *   socket/fcntl(O_NONBLOCK)/recvfrom(MSG_DONTWAIT)/sendto, inet_pton.
 *
 * Priority (fixed 13 Dec after I6 showed 10f): the timer pulse is delivered at the configured priority
 * (SIGEV_PULSE_INIT priority = cfg.prio; SIGEV_PULSE_PRIO_INHERIT would mean "initial priority of the process")
 * and the channel uses _NTO_CHF_FIXED_PRIORITY ("a thread's priority isn't affected by messages it receives").
 * Every cycle, after the pulse, the thread's policy, assigned priority (sched_priority) and CURRENT priority
 * (sched_curpriority, the one the kernel schedules with) are checked; any mismatch stops the controller with
 * exit code 3. Docs: evidence/v0.1/step8b_priority_fix/01_docs.txt, 02_sched_param_header.txt.
 * Test-only negative control: building with -DSAROS_FAULT_PRIO_INHERIT restores the old pulse settings to
 * prove the check fails clearly. Never use that build for real runs.
 *
 * v0.2 recorder publishing (only with -R <shm_name>; without -R behaviour is unchanged from v0.1):
 *   start-up (before the timer starts): shm_open the recorder's ring (created by saros-rec), fstat, mmap,
 *   saros_ring_check, pre-touch every page, ConnectAttach to the recorder's channel. Any failure -> exit 1.
 *   per action, after the SRCM is sent: saros_rec_fill (refuses unless echo_sim_step == the state's sim_step),
 *   saros_ring_push (never waits; full ring -> record dropped and counted), MsgSendPulse (kernel docs:
 *   "nonblocking", blocking states: none; failure counted). No file I/O, no locks, no waiting in the loop.
 *   exit: final counters + producer_done (release) are written to the ring header, then a last wake-up pulse.
 *
 * Usage: saros-ctrl [-H host=10.0.2.2] [-p port=50000] [-r rate_hz=100] [-d duration_s=60] [-P prio=50] [-R /shm]
 * Exit codes: 0 normal, 1 setup/runtime error, 2 usage error, 3 priority check failed.
 */
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <netinet/in.h>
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
#include <sys/socket.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

#include "../common/saros_clamp.h"
#include "../common/saros_ring.h"
#include "../common/saros_wire.h"

#define PULSE_CODE_TICK (_PULSE_CODE_MINAVAIL + 1)
#define PULSE_CODE_REC_NOTIFY (_PULSE_CODE_MINAVAIL + 2) /* must match saros-rec */
#define RX_BUF 2048
#define MAX_DRAIN 64 /* bound the work per cycle if the socket is flooded */

static volatile sig_atomic_t g_stop = 0;
static void on_signal(int sig)
{
    (void)sig;
    g_stop = 1;
}

typedef struct {
    const char *host;
    int port;
    long rate_hz;
    long duration_s;
    int prio;
    const char *rec_shm; /* NULL: no recorder (v0.1 behaviour) */
} config_t;

/* v0.2 recorder publishing state (all fields used only by the controller thread) */
typedef struct {
    saros_ring_t *ring;
    size_t bytes;
    int coid;
    uint64_t pushed, dropped_full, notify_ok, notify_fail, pair_errors;
    int first_notify_errno;
    uint64_t pub_max_ns, pub_sum_ns, pub_n;
} rec_pub_t;

/* start-up only (before the periodic timer): attach to the recorder's ring and channel */
static int rec_attach(const char *name, rec_pub_t *rp)
{
    memset(rp, 0, sizeof *rp);
    rp->coid = -1;
    int fd = shm_open(name, O_RDWR, 0);
    if (fd < 0) {
        fprintf(stderr, "saros-ctrl: recorder shm_open(%s): %s (start saros-rec first)\n", name, strerror(errno));
        return -1;
    }
    struct stat sb;
    if (fstat(fd, &sb) != 0 || sb.st_size <= 0) {
        fprintf(stderr, "saros-ctrl: recorder fstat(%s) failed\n", name);
        close(fd);
        return -1;
    }
    rp->bytes = (size_t)sb.st_size;
    void *m = mmap(NULL, rp->bytes, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    close(fd);
    if (m == MAP_FAILED) {
        perror("saros-ctrl: recorder mmap");
        return -1;
    }
    rp->ring = (saros_ring_t *)m;
    if (saros_ring_check(rp->ring, rp->bytes) != SAROS_RING_OK) {
        fprintf(stderr, "saros-ctrl: recorder ring header invalid or not ready (%s, %zu bytes)\n", name, rp->bytes);
        munmap(m, rp->bytes);
        rp->ring = NULL;
        return -1;
    }
    /* pre-touch every page now, so the control loop takes no first-access page faults on the ring */
    volatile uint8_t sink = 0;
    for (size_t off = 0; off < rp->bytes; off += 4096) sink ^= ((volatile uint8_t *)m)[off];
    (void)sink;
    rp->coid = ConnectAttach(0, rp->ring->rec_pid, rp->ring->rec_chid, _NTO_SIDE_CHANNEL, 0);
    if (rp->coid < 0) {
        fprintf(stderr, "saros-ctrl: ConnectAttach to recorder pid %d chid %d: %s\n", rp->ring->rec_pid,
                rp->ring->rec_chid, strerror(errno));
        munmap(m, rp->bytes);
        rp->ring = NULL;
        return -1;
    }
    if (rp->ring->rec_prio >= 50) { /* the recorder must stay below the controller */
        fprintf(stderr, "saros-ctrl: recorder priority %d is not below the controller\n", rp->ring->rec_prio);
        ConnectDetach(rp->coid);
        munmap(m, rp->bytes);
        rp->ring = NULL;
        return -1;
    }
    atomic_store_explicit(&rp->ring->producer_attached, 1u, memory_order_release);
    return 0;
}

/* in the control loop: never blocks, never does I/O. Counters mirrored into the ring header (relaxed). */
static void rec_publish(rec_pub_t *rp, const saros_cmd_t *c, const saros_state_t *s, uint32_t filter_rc,
                        uint64_t (*clk)(void))
{
    const uint64_t t0 = clk();
    saros_rec_t rec;
    if (saros_rec_fill(&rec, c, s, filter_rc) != SAROS_RING_OK) {
        rp->pair_errors++;
        atomic_store_explicit(&rp->ring->pair_errors, rp->pair_errors, memory_order_relaxed);
    } else if (saros_ring_push(rp->ring, &rec) == SAROS_RING_OK) {
        rp->pushed++;
        if (MsgSendPulse(rp->coid, rp->ring->rec_prio, PULSE_CODE_REC_NOTIFY, 0) == -1) {
            if (!rp->notify_fail) rp->first_notify_errno = errno;
            rp->notify_fail++;
            atomic_store_explicit(&rp->ring->notify_fail, rp->notify_fail, memory_order_relaxed);
        } else {
            rp->notify_ok++;
            atomic_store_explicit(&rp->ring->notify_ok, rp->notify_ok, memory_order_relaxed);
        }
    } else {
        rp->dropped_full++; /* ring full: recorder behind; the controller does not wait */
    }
    const uint64_t d = clk() - t0;
    if (d > rp->pub_max_ns) rp->pub_max_ns = d;
    rp->pub_sum_ns += d;
    rp->pub_n++;
}

typedef struct {
    uint64_t cycles, hello_sent, actions_sent, shutdown_sent;
    uint64_t states_rx, bad_size, bad_magic, foreign_rx, recv_errors, drain_limited;
    uint64_t send_errors, nonfinite_blocked, init_rejected, wrong_pulse;
    uint32_t missed_state_total;
    int64_t init_cycle;
    uint64_t period_min_ns, period_max_ns, period_sum_ns, period_n;
    uint64_t overrun_max_us, overruns_ge_1ms, late_ge_period;
    uint64_t prio_checks;
    int prio_first_pulse_cur, prio_cur_min, prio_cur_max;
} stats_t;

/* 0 if the calling thread is SCHED_FIFO with assigned AND current priority == prio; else -1 (values returned) */
static int check_priority(int prio, int *policy, int *assigned, int *current)
{
    struct sched_param p;
    memset(&p, 0, sizeof p);
    *policy = -1;
    *assigned = *current = -1;
    if (pthread_getschedparam(pthread_self(), policy, &p) != 0) return -1;
    *assigned = p.sched_priority;
    *current = p.sched_curpriority;
    return (*policy == SCHED_FIFO && *assigned == prio && *current == prio) ? 0 : -1;
}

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

static int parse_args(int argc, char **argv, config_t *c)
{
    c->host = "10.0.2.2";
    c->port = 50000;
    c->rate_hz = 100;
    c->duration_s = 60;
    c->prio = 50;
    c->rec_shm = NULL;
    int opt;
    long v;
    while ((opt = getopt(argc, argv, "H:p:r:d:P:R:h")) != -1) {
        switch (opt) {
        case 'H': c->host = optarg; break;
        case 'p': if (parse_long(optarg, 1, 65535, &v)) return -1; c->port = (int)v; break;
        case 'r': if (parse_long(optarg, 1, 1000, &v)) return -1; c->rate_hz = v; break;
        case 'd': if (parse_long(optarg, 1, 86400, &v)) return -1; c->duration_s = v; break;
        case 'P': if (parse_long(optarg, 1, 253, &v)) return -1; c->prio = (int)v; break;
        case 'R': if (optarg[0] != '/') return -1; c->rec_shm = optarg; break;
        default: return -1;
        }
    }
    return optind == argc ? 0 : -1;
}

static void send_cmd(int s, const struct sockaddr_in *dst, const saros_cmd_t *c, stats_t *st)
{
    uint8_t b[SAROS_CMD_SIZE];
    if (!(c->flags & (SAROS_CM_HELLO | SAROS_CM_SHUTDOWN)) && !saros_vec_finite(c->cmd)) {
        st->nonfinite_blocked++; /* defence in depth: never send a non-finite action */
        return;
    }
    saros_cmd_encode(c, b);
    if (sendto(s, b, sizeof b, 0, (const struct sockaddr *)dst, sizeof *dst) != (ssize_t)sizeof b) st->send_errors++;
}

static void print_summary(const config_t *cfg, const stats_t *st, const saros_cmd_filter_t *f, const char *why)
{
    printf("saros-ctrl summary: stop=%s host=%s port=%d rate_hz=%ld duration_s=%ld prio=%d\n", why, cfg->host, cfg->port,
           cfg->rate_hz, cfg->duration_s, cfg->prio);
    printf("  cycles=%llu actions_sent=%llu hello_sent=%llu shutdown_sent=%llu init_cycle=%lld init_rejected=%llu\n",
           (unsigned long long)st->cycles, (unsigned long long)st->actions_sent, (unsigned long long)st->hello_sent,
           (unsigned long long)st->shutdown_sent, (long long)st->init_cycle, (unsigned long long)st->init_rejected);
    printf("  states_rx=%llu bad_size=%llu bad_magic=%llu foreign_rx=%llu recv_errors=%llu drain_limited=%llu "
           "missed_state_total=%u\n",
           (unsigned long long)st->states_rx, (unsigned long long)st->bad_size, (unsigned long long)st->bad_magic,
           (unsigned long long)st->foreign_rx, (unsigned long long)st->recv_errors,
           (unsigned long long)st->drain_limited, st->missed_state_total);
    printf("  filter_rejected=%u nonfinite_blocked=%llu send_errors=%llu wrong_pulse=%llu\n", f->rejected_total,
           (unsigned long long)st->nonfinite_blocked, (unsigned long long)st->send_errors,
           (unsigned long long)st->wrong_pulse);
    printf("  priority: policy=SCHED_FIFO expected=%d checks_passed=%llu first_pulse_current=%d current_min=%d current_max=%d\n",
           cfg->prio, (unsigned long long)st->prio_checks, st->prio_first_pulse_cur, st->prio_cur_min, st->prio_cur_max);
    if (st->period_n)
        printf("  timing [QEMU TCG emulation, guest CLOCK_MONOTONIC]: period_ms min=%.3f mean=%.4f max=%.3f; "
               "overrun_max_us=%llu overruns_ge_1ms=%llu late_ge_period=%llu\n",
               st->period_min_ns / 1e6, (double)st->period_sum_ns / st->period_n / 1e6, st->period_max_ns / 1e6,
               (unsigned long long)st->overrun_max_us, (unsigned long long)st->overruns_ge_1ms,
               (unsigned long long)st->late_ge_period);
    fflush(stdout);
}

int main(int argc, char **argv)
{
    config_t cfg;
    if (parse_args(argc, argv, &cfg) != 0) {
        fprintf(stderr, "usage: saros-ctrl [-H host] [-p port] [-r rate_hz 1..1000] [-d duration_s] [-P prio 1..253] "
                        "[-R /recorder_shm]\n");
        return 2;
    }
    struct sockaddr_in dst;
    memset(&dst, 0, sizeof dst);
    dst.sin_family = AF_INET;
    dst.sin_port = htons((uint16_t)cfg.port);
    if (inet_pton(AF_INET, cfg.host, &dst.sin_addr) != 1) {
        fprintf(stderr, "saros-ctrl: invalid IPv4 host address '%s'\n", cfg.host);
        return 2;
    }
    if (!saros_limits_valid(&SAROS_SO101_LIMITS)) {
        fprintf(stderr, "saros-ctrl: built-in joint limits invalid\n");
        return 1;
    }

    struct sigaction sa;
    memset(&sa, 0, sizeof sa);
    sa.sa_handler = on_signal;
    sigemptyset(&sa.sa_mask);
    if (sigaction(SIGINT, &sa, NULL) != 0 || sigaction(SIGTERM, &sa, NULL) != 0) {
        perror("saros-ctrl: sigaction");
        return 1;
    }

    /* scheduling */
    struct sched_param sp;
    memset(&sp, 0, sizeof sp);
    sp.sched_priority = cfg.prio;
    int rc = pthread_setschedparam(pthread_self(), SCHED_FIFO, &sp);
    if (rc != 0) {
        fprintf(stderr, "saros-ctrl: pthread_setschedparam(SCHED_FIFO, %d): %s\n", cfg.prio, strerror(rc));
        return 1;
    }
    int policy, assigned, current;
    if (check_priority(cfg.prio, &policy, &assigned, &current) != 0) {
        fprintf(stderr, "saros-ctrl: start-up scheduling check failed: policy=%d assigned=%d current=%d (expected SCHED_FIFO %d)\n",
                policy, assigned, current, cfg.prio);
        return 3;
    }

    /* UDP socket, non-blocking */
    int s = socket(AF_INET, SOCK_DGRAM, 0);
    if (s < 0) {
        perror("saros-ctrl: socket");
        return 1;
    }
    int fl = fcntl(s, F_GETFL, 0);
    if (fl < 0 || fcntl(s, F_SETFL, fl | O_NONBLOCK) < 0) {
        perror("saros-ctrl: fcntl(O_NONBLOCK)");
        close(s);
        return 1;
    }

    /* v0.2: optional recorder, attached before the periodic timer starts */
    rec_pub_t rp;
    memset(&rp, 0, sizeof rp);
    rp.coid = -1;
    if (cfg.rec_shm && rec_attach(cfg.rec_shm, &rp) != 0) {
        close(s);
        return 1;
    }
    /* periodic timer -> pulse on a private channel */
#ifndef SAROS_FAULT_PRIO_INHERIT
    int chid = ChannelCreate(_NTO_CHF_PRIVATE | _NTO_CHF_FIXED_PRIORITY);
#else
    int chid = ChannelCreate(_NTO_CHF_PRIVATE); /* TEST-ONLY negative control: old behaviour */
#endif
    if (chid < 0) {
        perror("saros-ctrl: ChannelCreate");
        close(s);
        return 1;
    }
    int coid = ConnectAttach(0, 0, chid, _NTO_SIDE_CHANNEL, 0);
    if (coid < 0) {
        perror("saros-ctrl: ConnectAttach");
        ChannelDestroy(chid);
        close(s);
        return 1;
    }
    struct sigevent ev;
    memset(&ev, 0, sizeof ev);
#ifndef SAROS_FAULT_PRIO_INHERIT
    SIGEV_PULSE_INIT(&ev, coid, cfg.prio, PULSE_CODE_TICK, 0); /* pulse delivered at the controller priority */
#else
    SIGEV_PULSE_INIT(&ev, coid, SIGEV_PULSE_PRIO_INHERIT, PULSE_CODE_TICK, 0); /* TEST-ONLY: old behaviour */
#endif
    timer_t tid;
    if (timer_create(CLOCK_MONOTONIC, &ev, &tid) != 0) {
        perror("saros-ctrl: timer_create");
        ConnectDetach(coid);
        ChannelDestroy(chid);
        close(s);
        return 1;
    }
    const uint64_t period_ns = 1000000000ull / (uint64_t)cfg.rate_hz;
    struct itimerspec its;
    memset(&its, 0, sizeof its);
    its.it_value.tv_sec = (time_t)(period_ns / 1000000000ull);
    its.it_value.tv_nsec = (long)(period_ns % 1000000000ull);
    its.it_interval = its.it_value;
    if (timer_settime(tid, 0, &its, NULL) != 0) {
        perror("saros-ctrl: timer_settime");
        timer_delete(tid);
        ConnectDetach(coid);
        ChannelDestroy(chid);
        close(s);
        return 1;
    }
#ifdef SAROS_FAULT_PRIO_INHERIT
    printf("saros-ctrl: *** TEST-ONLY BUILD (SAROS_FAULT_PRIO_INHERIT): old pulse priority settings ***\n");
#endif
    printf("saros-ctrl: running host=%s port=%d rate_hz=%ld duration_s=%ld SCHED_FIFO prio=%d (start-up current prio %d)\n",
           cfg.host, cfg.port, cfg.rate_hz, cfg.duration_s, cfg.prio, current);
    fflush(stdout);

    stats_t st;
    memset(&st, 0, sizeof st);
    st.init_cycle = -1;
    st.period_min_ns = UINT64_MAX;
    st.prio_first_pulse_cur = st.prio_cur_min = st.prio_cur_max = -1;
    saros_cmd_filter_t filt;
    memset(&filt, 0, sizeof filt);
    saros_state_t last;
    memset(&last, 0, sizeof last);
    int have_state = 0;
    const uint64_t n_cycles = (uint64_t)cfg.duration_s * (uint64_t)cfg.rate_hz;
    uint64_t t0 = 0, prev = 0, k = 0;
    const char *why = "duration";

    while (k < n_cycles) {
        struct _pulse p;
        if (MsgReceivePulse(chid, &p, sizeof p, NULL) == -1) {
            if (errno == EINTR && g_stop) {
                why = "signal";
                break;
            }
            if (errno == EINTR) continue;
            perror("saros-ctrl: MsgReceivePulse");
            why = "error";
            break;
        }
        if (g_stop) {
            why = "signal";
            break;
        }
        if (p.code != PULSE_CODE_TICK) {
            st.wrong_pulse++;
            continue;
        }
        const uint64_t t = now_ns();
        /* priority must still be SCHED_FIFO cfg.prio (assigned AND current) after every pulse */
        if (check_priority(cfg.prio, &policy, &assigned, &current) != 0) {
            fprintf(stderr, "saros-ctrl: PRIORITY CHECK FAILED after pulse at cycle %llu: policy=%d assigned=%d current=%d "
                    "(expected SCHED_FIFO %d)\n", (unsigned long long)k, policy, assigned, current, cfg.prio);
            st.prio_first_pulse_cur = k == 0 ? current : st.prio_first_pulse_cur;
            why = "priority_lost";
            break;
        }
        st.prio_checks++;
        if (k == 0) {
            st.prio_first_pulse_cur = current;
            st.prio_cur_min = st.prio_cur_max = current;
        }
        if (current < st.prio_cur_min) st.prio_cur_min = current;
        if (current > st.prio_cur_max) st.prio_cur_max = current;
        if (k == 0) t0 = t;
        const uint64_t ideal = t0 + k * period_ns;
        const uint64_t over_us = t > ideal ? (t - ideal) / 1000u : 0;
        if (over_us > st.overrun_max_us) st.overrun_max_us = over_us;
        if (over_us >= 1000) st.overruns_ge_1ms++;
        if (over_us * 1000u >= period_ns) st.late_ge_period++;
        if (k > 0) {
            const uint64_t d = t - prev;
            if (d < st.period_min_ns) st.period_min_ns = d;
            if (d > st.period_max_ns) st.period_max_ns = d;
            st.period_sum_ns += d;
            st.period_n++;
        }
        prev = t;

        /* 2. drain pending datagrams, keep the newest valid state from the configured peer */
        int got_new = 0;
        for (int i = 0; i < MAX_DRAIN; i++) {
            uint8_t buf[RX_BUF];
            struct sockaddr_in src;
            socklen_t sl = sizeof src;
            ssize_t n = recvfrom(s, buf, sizeof buf, MSG_DONTWAIT, (struct sockaddr *)&src, &sl);
            if (n < 0) {
                if (errno != EWOULDBLOCK && errno != EAGAIN && errno != EINTR) st.recv_errors++;
                break;
            }
            if (i == MAX_DRAIN - 1) st.drain_limited++;
            if (sl < (socklen_t)sizeof src || src.sin_family != AF_INET || src.sin_addr.s_addr != dst.sin_addr.s_addr ||
                src.sin_port != dst.sin_port) {
                st.foreign_rx++;
                continue;
            }
            saros_state_t cand;
            int drc = saros_state_decode(buf, (size_t)n, &cand);
            if (drc == SAROS_E_SIZE) {
                st.bad_size++;
                continue;
            }
            if (drc != SAROS_OK) {
                st.bad_magic++;
                continue;
            }
            st.states_rx++;
            if (!have_state || cand.sim_step >= last.sim_step) {
                last = cand;
                have_state = 1;
                got_new = 1;
            }
        }
        if (!got_new && have_state) st.missed_state_total++;

        /* 4-7. build and send the command */
        saros_cmd_t c;
        memset(&c, 0, sizeof c);
        c.cycle = k;
        c.t_cycle_ns = t;
        c.loop_overrun_us = over_us > UINT32_MAX ? UINT32_MAX : (uint32_t)over_us;
        c.missed_state_total = st.missed_state_total;
        if (got_new && !filt.initialised) { /* validate each newly received state until one is finite */
            int irc = saros_filter_init(&filt, last.q, &SAROS_SO101_LIMITS);
            if (irc == SAROS_CLAMP_OK)
                st.init_cycle = (int64_t)k;
            else
                st.init_rejected++; /* non-finite initial state: keep asking with HELLO */
        }
        if (!filt.initialised) {
            c.flags = SAROS_CM_HELLO;
            send_cmd(s, &dst, &c, &st);
            st.hello_sent++;
        } else {
            int arc = saros_filter_apply(&filt, last.target, &SAROS_SO101_LIMITS, c.cmd);
            if (arc == SAROS_CLAMP_OK || arc == SAROS_CLAMP_REJECTED) {
                c.echo_sim_step = last.sim_step;
                send_cmd(s, &dst, &c, &st);
                st.actions_sent++;
                if (rp.ring) rec_publish(&rp, &c, &last, arc == SAROS_CLAMP_REJECTED ? 1u : 0u, now_ns);
            } else {
                fprintf(stderr, "saros-ctrl: filter error %d at cycle %llu\n", arc, (unsigned long long)k);
                why = "filter_error";
                break;
            }
        }
        st.cycles++;
        k++;
    }

    /* SHUTDOWN: no action */
    saros_cmd_t sd;
    memset(&sd, 0, sizeof sd);
    sd.cycle = k;
    sd.t_cycle_ns = now_ns();
    sd.missed_state_total = st.missed_state_total;
    sd.flags = SAROS_CM_SHUTDOWN;
    send_cmd(s, &dst, &sd, &st);
    st.shutdown_sent++;

    timer_delete(tid);
    ConnectDetach(coid);
    ChannelDestroy(chid);
    close(s);
    int final_pulse_rc = 0;
    if (rp.ring) { /* final counters, then producer_done (release): the recorder drains everything before it */
        atomic_store_explicit(&rp.ring->final_actions, st.actions_sent, memory_order_relaxed);
        atomic_store_explicit(&rp.ring->producer_done, 1u, memory_order_release);
        final_pulse_rc = MsgSendPulse(rp.coid, rp.ring->rec_prio, PULSE_CODE_REC_NOTIFY, 1); /* wake-up only, not counted */
    }
    print_summary(&cfg, &st, &filt, why);
    if (rp.ring) {
        printf("  recorder: shm=%s rec_pushed=%llu rec_dropped_full=%llu rec_pair_errors=%llu notify_ok=%llu "
               "notify_fail=%llu first_notify_errno=%d final_wake_pulse=%s\n",
               cfg.rec_shm, (unsigned long long)rp.pushed, (unsigned long long)rp.dropped_full,
               (unsigned long long)rp.pair_errors, (unsigned long long)rp.notify_ok, (unsigned long long)rp.notify_fail,
               rp.first_notify_errno, final_pulse_rc == -1 ? "failed" : "ok");
        if (rp.pub_n)
            printf("  publish cost [QEMU TCG emulation, guest CLOCK_MONOTONIC; fill+push+MsgSendPulse]: n=%llu "
                   "mean_us=%.2f max_us=%.2f\n",
                   (unsigned long long)rp.pub_n, (double)rp.pub_sum_ns / rp.pub_n / 1e3, rp.pub_max_ns / 1e3);
        fflush(stdout);
        ConnectDetach(rp.coid);
        munmap((void *)rp.ring, rp.bytes);
    }
    if (strcmp(why, "priority_lost") == 0) return 3;
    return strcmp(why, "error") == 0 || strcmp(why, "filter_error") == 0 ? 1 : 0;
}

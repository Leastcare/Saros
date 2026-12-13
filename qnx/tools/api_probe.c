/*
 * SAROS v0.1 step 2 (R2): API probe for QNX 8.0.
 * Exercises exactly the QNX APIs that saros-ctrl will use, so they are proven by compile AND run:
 *   ChannelCreate / ConnectAttach(_NTO_SIDE_CHANNEL)  <sys/neutrino.h>
 *   SIGEV_PULSE_INIT                                   <sys/siginfo.h>
 *   timer_create(CLOCK_MONOTONIC) / timer_settime      <time.h>
 *   MsgReceivePulse                                    <sys/neutrino.h>
 *   pthread_setschedparam / getschedparam (SCHED_FIFO) <pthread.h>, <sched.h>
 *   socket(AF_INET, SOCK_DGRAM) + fcntl(O_NONBLOCK) + recvfrom(MSG_DONTWAIT)
 * Usage: api_probe [period_ms=10] [ticks=200] [prio=50]
 * Timing output comes from QEMU TCG software emulation: not a real-time measurement.
 */
#include <errno.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <pthread.h>
#include <sched.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/neutrino.h>
#include <sys/siginfo.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

#define PULSE_CODE_TICK (_PULSE_CODE_MINAVAIL + 1)

static uint64_t now_ns(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000000000ull + (uint64_t)ts.tv_nsec;
}

int main(int argc, char **argv)
{
    long period_ms = argc > 1 ? strtol(argv[1], NULL, 10) : 10;
    long ticks = argc > 2 ? strtol(argv[2], NULL, 10) : 200;
    int prio = argc > 3 ? (int)strtol(argv[3], NULL, 10) : 50;
    if (period_ms <= 0 || ticks <= 1 || prio <= 0) {
        fprintf(stderr, "usage: api_probe [period_ms] [ticks>1] [prio]\n");
        return 2;
    }

    /* 1. scheduling */
    struct sched_param sp;
    memset(&sp, 0, sizeof sp);
    sp.sched_priority = prio;
    int rc = pthread_setschedparam(pthread_self(), SCHED_FIFO, &sp);
    if (rc != 0) {
        fprintf(stderr, "pthread_setschedparam: %s\n", strerror(rc));
        return 1;
    }
    int policy = -1;
    struct sched_param got;
    memset(&got, 0, sizeof got);
    rc = pthread_getschedparam(pthread_self(), &policy, &got);
    printf("sched: rc=%d policy=%d (SCHED_FIFO=%d) priority=%d  fifo range [%d..%d]\n", rc, policy, SCHED_FIFO,
           got.sched_priority, sched_get_priority_min(SCHED_FIFO), sched_get_priority_max(SCHED_FIFO));

    /* 2. UDP socket, non-blocking */
    int s = socket(AF_INET, SOCK_DGRAM, 0);
    if (s < 0) {
        perror("socket");
        return 1;
    }
    int fl = fcntl(s, F_GETFL, 0);
    if (fl < 0 || fcntl(s, F_SETFL, fl | O_NONBLOCK) < 0) {
        perror("fcntl O_NONBLOCK");
        return 1;
    }
    char buf[16];
    ssize_t n = recvfrom(s, buf, sizeof buf, MSG_DONTWAIT, NULL, NULL);
    int e = errno;
    printf("udp: socket ok, O_NONBLOCK set, recvfrom on empty socket returned %zd errno=%d (%s) EWOULDBLOCK=%d\n", n,
           e, strerror(e), EWOULDBLOCK);
    close(s);

    /* 3. channel + side-channel connection for pulses */
    int chid = ChannelCreate(_NTO_CHF_PRIVATE);
    if (chid < 0) {
        perror("ChannelCreate");
        return 1;
    }
    int coid = ConnectAttach(0, 0, chid, _NTO_SIDE_CHANNEL, 0);
    if (coid < 0) {
        perror("ConnectAttach");
        return 1;
    }

    /* 4. periodic CLOCK_MONOTONIC timer delivering a pulse */
    struct sigevent ev;
    memset(&ev, 0, sizeof ev);
    SIGEV_PULSE_INIT(&ev, coid, SIGEV_PULSE_PRIO_INHERIT, PULSE_CODE_TICK, 0);
    timer_t tid;
    if (timer_create(CLOCK_MONOTONIC, &ev, &tid) != 0) {
        perror("timer_create");
        return 1;
    }
    struct itimerspec its;
    memset(&its, 0, sizeof its);
    its.it_value.tv_nsec = period_ms * 1000000L;
    its.it_interval.tv_nsec = period_ms * 1000000L;
    if (timer_settime(tid, 0, &its, NULL) != 0) {
        perror("timer_settime");
        return 1;
    }

    /* 5. receive ticks and measure intervals on the guest monotonic clock */
    uint64_t prev = 0, sum = 0, mn = UINT64_MAX, mx = 0, t0 = 0;
    long got_ticks = 0, wrong_code = 0;
    while (got_ticks < ticks) {
        struct _pulse p;
        if (MsgReceivePulse(chid, &p, sizeof p, NULL) == -1) {
            perror("MsgReceivePulse");
            return 1;
        }
        if (p.code != PULSE_CODE_TICK) {
            wrong_code++;
            continue;
        }
        uint64_t t = now_ns();
        if (got_ticks == 0) {
            t0 = t;
        } else {
            uint64_t d = t - prev;
            sum += d;
            if (d < mn) mn = d;
            if (d > mx) mx = d;
        }
        prev = t;
        got_ticks++;
    }
    timer_delete(tid);
    ConnectDetach(coid);
    ChannelDestroy(chid);

    long nint = ticks - 1;
    printf("timer: period %ld ms, %ld pulses received, %ld foreign pulses\n", period_ms, got_ticks, wrong_code);
    printf("timer intervals [QEMU TCG emulation, guest CLOCK_MONOTONIC]: n=%ld min=%.3f ms mean=%.3f ms max=%.3f ms "
           "total=%.3f s (expected %.3f s)\n",
           nint, mn / 1e6, (double)sum / nint / 1e6, mx / 1e6, (prev - t0) / 1e9, nint * period_ms / 1000.0);
    printf("api_probe: OK\n");
    return 0;
}

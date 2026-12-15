/*
 * saros-load: SAROS v0.4 controlled CPU load (benchmark only). Portable POSIX C, built for QNX (qcc) and Linux (gcc)
 * from this same source. Forks W workers; each worker repeats a P ms window: busy-spin for D % of the window
 * (CLOCK_MONOTONIC), then nanosleep for the rest. Runs for T seconds, then each worker prints the busy fraction it
 * achieved. Workers inherit the caller's scheduling (no priority change). Not part of the controller or recorder.
 * Usage: saros-load [-w workers=2] [-d duty_pct=75] [-p window_ms=10] [-t seconds=60]
 */
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static uint64_t now_ns(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000000000ull + (uint64_t)ts.tv_nsec;
}

static int parse(const char *s, long lo, long hi, long *out)
{
    char *e = NULL;
    errno = 0;
    long v = strtol(s, &e, 10);
    if (errno || !e || *e || v < lo || v > hi) return -1;
    *out = v;
    return 0;
}

static void worker(int id, long duty, long win_ms, long secs)
{
    const uint64_t win = (uint64_t)win_ms * 1000000ull, busy = win * (uint64_t)duty / 100u;
    const uint64_t t0 = now_ns(), end = t0 + (uint64_t)secs * 1000000000ull;
    uint64_t busy_total = 0, windows = 0;
    volatile uint64_t sink = 0;
    while (now_ns() < end) {
        const uint64_t w0 = now_ns();
        while (now_ns() - w0 < busy) sink++;
        busy_total += now_ns() - w0;
        windows++;
        const uint64_t used = now_ns() - w0;
        if (used < win) {
            struct timespec ts = {0, (long)(win - used)};
            nanosleep(&ts, NULL);
        }
    }
    const double wall = (double)(now_ns() - t0);
    printf("saros-load worker %d: windows=%llu busy_fraction=%.3f (target %.2f) wall_s=%.2f\n", id,
           (unsigned long long)windows, busy_total / wall, duty / 100.0, wall / 1e9);
    fflush(stdout);
    (void)sink;
}

int main(int argc, char **argv)
{
    long w = 2, d = 75, p = 10, t = 60;
    int opt;
    while ((opt = getopt(argc, argv, "w:d:p:t:h")) != -1) {
        switch (opt) {
        case 'w': if (parse(optarg, 1, 64, &w)) goto usage; break;
        case 'd': if (parse(optarg, 1, 100, &d)) goto usage; break;
        case 'p': if (parse(optarg, 1, 1000, &p)) goto usage; break;
        case 't': if (parse(optarg, 1, 3600, &t)) goto usage; break;
        default: goto usage;
        }
    }
    if (optind != argc) goto usage;
    printf("saros-load: workers=%ld duty_pct=%ld window_ms=%ld seconds=%ld\n", w, d, p, t);
    fflush(stdout);
    for (long i = 0; i < w; i++) {
        pid_t pid = fork();
        if (pid < 0) {
            perror("saros-load: fork");
            return 1;
        }
        if (pid == 0) {
            worker((int)i, d, p, t);
            _exit(0);
        }
    }
    int st, bad = 0;
    while (wait(&st) > 0)
        if (!WIFEXITED(st) || WEXITSTATUS(st) != 0) bad++;
    printf("saros-load: done, workers_failed=%d\n", bad);
    return bad ? 1 : 0;
usage:
    fprintf(stderr, "usage: saros-load [-w workers 1..64] [-d duty_pct 1..100] [-p window_ms] [-t seconds]\n");
    return 2;
}

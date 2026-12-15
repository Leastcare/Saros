/* Host unit tests for the SAROS v0.2 SPSC recorder ring (common/saros_ring.c).
 * R1 sizes/header  R2 order+content  R3 wraparound  R4 full/overflow accounting  R5 non-blocking producer
 * R6 corruption detection  R7 action-observation pairing  R8 threaded SPSC stress (ordering, loss accounting) */
#define _POSIX_C_SOURCE 200809L
#include <math.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "../common/saros_ring.h"

static int checks = 0, failures = 0;
#define CHECK(cond, ...)                                                       \
    do {                                                                       \
        checks++;                                                              \
        if (!(cond)) {                                                         \
            failures++;                                                        \
            printf("FAIL %s:%d: ", __FILE__, __LINE__);                        \
            printf(__VA_ARGS__);                                               \
            printf("\n");                                                      \
        }                                                                      \
    } while (0)

static saros_ring_t *new_ring(uint32_t cap, size_t *bytes_out)
{
    size_t b = saros_ring_bytes(cap);
    void *m = aligned_alloc(SAROS_CACHELINE, (b + SAROS_CACHELINE - 1) / SAROS_CACHELINE * SAROS_CACHELINE);
    if (!m) abort();
    memset(m, 0xA5, b); /* init must not rely on zeroed memory */
    saros_ring_t *r = (saros_ring_t *)m;
    if (saros_ring_init(r, b, cap) != SAROS_RING_OK) abort();
    saros_ring_set_ready(r, 1234, 5, 20);
    if (bytes_out) *bytes_out = b;
    return r;
}

static void make_rec(saros_rec_t *r, uint64_t k)
{
    saros_state_t s;
    saros_cmd_t c;
    memset(&s, 0, sizeof s);
    memset(&c, 0, sizeof c);
    s.sim_step = k;
    s.sim_time_ns = k * 10000000ull;
    for (int j = 0; j < SAROS_NJ; j++) {
        s.q[j] = (float)k * 0.001f + (float)j;
        s.qd[j] = -(float)j - 0.5f;
        s.target[j] = (float)(k % 97) * 0.01f;
        c.cmd[j] = s.target[j] * 0.5f;
    }
    s.episode_id = (uint32_t)(k / 1460);
    s.flags = (uint32_t)(k % 3);
    c.cycle = k + 1;
    c.echo_sim_step = k;
    c.t_cycle_ns = 1000ull + k;
    c.loop_overrun_us = (uint32_t)(k % 7);
    c.missed_state_total = (uint32_t)(k / 100);
    if (saros_rec_fill(r, &c, &s, (uint32_t)(k & 1)) != SAROS_RING_OK) abort();
}

static int rec_matches(const saros_rec_t *got, uint64_t k)
{
    saros_rec_t want;
    make_rec(&want, k);
    want.seq = got->seq;
    want.crc32 = saros_rec_crc(&want);
    return memcmp(&want, got, sizeof want) == 0;
}

static void t_sizes(void)
{
    CHECK(saros_ring_bytes(0) == 0 && saros_ring_bytes(1) == 0 && saros_ring_bytes(3) == 0 && saros_ring_bytes(1000) == 0,
          "non power of two capacity rejected");
    CHECK(saros_ring_bytes(SAROS_RING_MAX_CAP * 2u) == 0, "capacity above max rejected");
    CHECK(saros_ring_bytes(8) == 256 + 8 * 168, "bytes(8) = header + 8 records");
    CHECK(sizeof(saros_rec_t) == 168, "record 168 bytes");
    size_t b;
    saros_ring_t *r = new_ring(8, &b);
    CHECK(saros_ring_check(r, b) == SAROS_RING_OK, "valid header accepted");
    CHECK(saros_ring_check(r, b + 8) == SAROS_RING_E_HDR, "size mismatch rejected");
    r->magic ^= 1;
    CHECK(saros_ring_check(r, b) == SAROS_RING_E_HDR, "bad magic rejected");
    r->magic ^= 1;
    r->rec_size = 100;
    CHECK(saros_ring_check(r, b) == SAROS_RING_E_HDR, "bad record size rejected");
    r->rec_size = sizeof(saros_rec_t);
    atomic_store(&r->ready, 0u);
    CHECK(saros_ring_check(r, b) == SAROS_RING_E_HDR, "not-ready ring rejected");
    CHECK(saros_ring_init(r, b - 1, 8) == SAROS_RING_E_ARG, "init with too small region rejected");
    free(r);
    /* CRC-32 reference value: zlib.crc32(b"123456789") == 0xCBF43926 */
    CHECK(saros_crc32("123456789", 9) == 0xCBF43926u, "CRC-32 check value");
}

static void t_order(void)
{
    saros_ring_t *r = new_ring(16, NULL);
    saros_rec_t rec, out;
    for (uint64_t k = 0; k < 10; k++) {
        make_rec(&rec, k);
        CHECK(saros_ring_push(r, &rec) == SAROS_RING_OK, "push %llu", (unsigned long long)k);
    }
    CHECK(saros_ring_used(r) == 10, "used 10");
    for (uint64_t k = 0; k < 10; k++) {
        CHECK(saros_ring_pop(r, &out) == SAROS_RING_OK, "pop %llu", (unsigned long long)k);
        CHECK(out.seq == k, "seq %llu == %llu", (unsigned long long)out.seq, (unsigned long long)k);
        CHECK(rec_matches(&out, k), "content of record %llu", (unsigned long long)k);
    }
    CHECK(saros_ring_pop(r, &out) == SAROS_RING_EMPTY, "empty after draining");
    free(r);
}

static void t_wrap(void)
{
    saros_ring_t *r = new_ring(8, NULL);
    saros_rec_t rec, out;
    uint64_t pushed = 0, popped = 0;
    int bad = 0;
    for (int round = 0; round < 2000; round++) { /* push 5, pop 3; drain when near full */
        for (int i = 0; i < 5; i++) {
            if (saros_ring_used(r) == 8) break;
            make_rec(&rec, pushed);
            if (saros_ring_push(r, &rec) != SAROS_RING_OK) bad++;
            pushed++;
        }
        for (int i = 0; i < 3 || saros_ring_used(r) > 4; i++) {
            if (saros_ring_pop(r, &out) != SAROS_RING_OK) break;
            if (out.seq != popped || !rec_matches(&out, popped)) bad++;
            popped++;
        }
    }
    while (saros_ring_pop(r, &out) == SAROS_RING_OK) {
        if (out.seq != popped || !rec_matches(&out, popped)) bad++;
        popped++;
    }
    CHECK(bad == 0, "wraparound: %d bad records", bad);
    CHECK(pushed == popped && pushed > 1000, "wraparound: pushed %llu popped %llu", (unsigned long long)pushed,
          (unsigned long long)popped);
    CHECK(atomic_load(&r->head) == pushed && atomic_load(&r->head) / 8 > 100, "head wrapped the 8-slot ring >100 times");
    CHECK(atomic_load(&r->dropped_full) == 0, "no drops in wraparound test");
    free(r);
}

static void t_full(void)
{
    saros_ring_t *r = new_ring(4, NULL);
    saros_rec_t rec, out;
    int ok = 0, full = 0;
    for (uint64_t k = 0; k < 10; k++) {
        make_rec(&rec, k);
        int rc = saros_ring_push(r, &rec);
        ok += rc == SAROS_RING_OK;
        full += rc == SAROS_RING_FULL;
    }
    CHECK(ok == 4 && full == 6, "cap 4: 4 accepted, 6 dropped (got %d, %d)", ok, full);
    CHECK(atomic_load(&r->attempts) == 10 && atomic_load(&r->dropped_full) == 6, "attempts 10, dropped_full 6");
    for (uint64_t k = 0; k < 4; k++) {
        CHECK(saros_ring_pop(r, &out) == SAROS_RING_OK && out.seq == k && rec_matches(&out, k),
              "oldest records kept, in order (%llu)", (unsigned long long)k);
    }
    make_rec(&rec, 10);
    CHECK(saros_ring_push(r, &rec) == SAROS_RING_OK, "push after drain");
    CHECK(saros_ring_pop(r, &out) == SAROS_RING_OK && out.seq == 10, "next seq is 10: gap 4..9 = 6 = dropped_full");
    CHECK(saros_ring_pop(r, &out) == SAROS_RING_EMPTY, "empty");
    free(r);
}

static double now_s(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec + ts.tv_nsec * 1e-9;
}

static void t_nonblocking(void)
{
    saros_ring_t *r = new_ring(4, NULL);
    saros_rec_t rec;
    for (uint64_t k = 0; k < 4; k++) {
        make_rec(&rec, k);
        saros_ring_push(r, &rec);
    }
    /* no consumer: every further push must return immediately with FULL */
    const int N = 1000000;
    int full = 0;
    double worst = 0, t_all = now_s();
    for (int i = 0; i < N; i++) {
        double t = now_s();
        full += saros_ring_push(r, &rec) == SAROS_RING_FULL;
        double d = now_s() - t;
        if (d > worst) worst = d;
    }
    t_all = now_s() - t_all;
    CHECK(full == N, "1e6 pushes on a full ring with no consumer all return FULL (%d)", full);
    CHECK(t_all < 5.0, "1e6 pushes finished in %.3f s (no waiting)", t_all);
    CHECK(atomic_load(&r->dropped_full) == (uint64_t)N, "every refused push counted");
    printf("info: non-blocking producer on full ring: %d pushes in %.3f s, worst single push %.1f us (host)\n", N, t_all,
           worst * 1e6);
    free(r);
}

static void t_corrupt(void)
{
    saros_ring_t *r = new_ring(4, NULL);
    saros_rec_t rec, out;
    make_rec(&rec, 7);
    saros_ring_push(r, &rec);
    ((uint8_t *)&r->slots[0])[60] ^= 0x01; /* flip one bit of obs_q */
    CHECK(saros_ring_pop(r, &out) == SAROS_RING_BADREC, "bit flip detected by CRC");
    CHECK(saros_ring_used(r) == 0, "bad record still consumed");
    make_rec(&rec, 8);
    saros_ring_push(r, &rec);
    r->slots[1].magic = 0;
    CHECK(saros_ring_pop(r, &out) == SAROS_RING_BADREC, "bad magic detected");
    free(r);
}

static void t_pairing(void)
{
    saros_state_t s;
    saros_cmd_t c;
    saros_rec_t out;
    memset(&s, 0, sizeof s);
    memset(&c, 0, sizeof c);
    s.sim_step = 41;
    c.echo_sim_step = 42;
    CHECK(saros_rec_fill(&out, &c, &s, 0) == SAROS_RING_E_PAIR, "mismatched echo_sim_step refused");
    CHECK(saros_rec_fill(NULL, &c, &s, 0) == SAROS_RING_E_ARG, "NULL refused");
    c.echo_sim_step = 41;
    s.sim_time_ns = 410000000ull;
    for (int j = 0; j < SAROS_NJ; j++) {
        s.q[j] = 0.1f * (float)j - 0.25f;
        s.qd[j] = 1.0f / (float)(j + 3);
        s.target[j] = -0.7f + (float)j * 0.3f;
        c.cmd[j] = s.target[j];
    }
    s.q[2] = -0.0f;
    s.episode_id = 3;
    s.flags = SAROS_ST_EPISODE_END;
    c.cycle = 99;
    c.t_cycle_ns = 123456789ull;
    c.loop_overrun_us = 17;
    c.missed_state_total = 2;
    CHECK(saros_rec_fill(&out, &c, &s, 1) == SAROS_RING_OK, "matched pair accepted");
    CHECK(out.echo_sim_step == 41 && out.cycle == 99 && out.t_cycle_ns == 123456789ull, "ids and timestamp copied");
    CHECK(memcmp(out.obs_q, s.q, sizeof s.q) == 0 && memcmp(out.obs_qd, s.qd, sizeof s.qd) == 0 &&
              memcmp(out.obs_target, s.target, sizeof s.target) == 0,
          "observation copied bit-exactly (incl. -0.0)");
    CHECK(memcmp(out.action, c.cmd, sizeof c.cmd) == 0, "action copied bit-exactly");
    CHECK(out.obs_sim_time_ns == s.sim_time_ns && out.obs_episode_id == 3 && out.obs_flags == SAROS_ST_EPISODE_END &&
              out.loop_overrun_us == 17 && out.missed_state_total == 2 && out.filter_rc == 1,
          "remaining fields copied");
}

/* R8: concurrent producer/consumer threads */
typedef struct {
    saros_ring_t *r;
    uint64_t n;
    int consumer_sleep_every;
    uint64_t got, bad, crc_bad, order_bad, gap_sum;
    volatile int done;
} stress_t;

static void *producer(void *arg)
{
    stress_t *st = (stress_t *)arg;
    saros_rec_t rec;
    for (uint64_t k = 0; k < st->n; k++) {
        make_rec(&rec, k); /* content derived from k; seq assigned by push == k */
        saros_ring_push(st->r, &rec);
    }
    __atomic_store_n(&st->done, 1, __ATOMIC_RELEASE);
    return NULL;
}

static void *consumer(void *arg)
{
    stress_t *st = (stress_t *)arg;
    saros_rec_t out;
    int64_t last = -1;
    for (;;) {
        int rc = saros_ring_pop(st->r, &out);
        if (rc == SAROS_RING_EMPTY) {
            if (__atomic_load_n(&st->done, __ATOMIC_ACQUIRE) && saros_ring_used(st->r) == 0) break;
            continue;
        }
        if (rc == SAROS_RING_BADREC) st->crc_bad++;
        if ((int64_t)out.seq <= last) st->order_bad++;
        if ((int64_t)out.seq > last + 1) st->gap_sum += out.seq - (uint64_t)(last + 1);
        if (!rec_matches(&out, out.seq)) st->bad++;
        last = (int64_t)out.seq;
        st->got++;
        if (st->consumer_sleep_every && st->got % (uint64_t)st->consumer_sleep_every == 0) {
            struct timespec ts = {0, 200000};
            nanosleep(&ts, NULL);
        }
    }
    if (last + 1 < (int64_t)st->n) st->gap_sum += st->n - (uint64_t)(last + 1); /* dropped at the end */
    return NULL;
}

static void run_stress(uint32_t cap, uint64_t n, int sleep_every, const char *name)
{
    stress_t st;
    memset(&st, 0, sizeof st);
    st.r = new_ring(cap, NULL);
    st.n = n;
    st.consumer_sleep_every = sleep_every;
    pthread_t a, b;
    pthread_create(&b, NULL, consumer, &st);
    pthread_create(&a, NULL, producer, &st);
    pthread_join(a, NULL);
    pthread_join(b, NULL);
    uint64_t dropped = atomic_load(&st.r->dropped_full);
    printf("info: stress %s cap=%u n=%llu received=%llu dropped_full=%llu\n", name, cap, (unsigned long long)n,
           (unsigned long long)st.got, (unsigned long long)dropped);
    CHECK(st.crc_bad == 0 && st.bad == 0, "%s: %llu CRC errors, %llu content errors", name,
          (unsigned long long)st.crc_bad, (unsigned long long)st.bad);
    CHECK(st.order_bad == 0, "%s: %llu out-of-order records", name, (unsigned long long)st.order_bad);
    CHECK(st.got + dropped == n, "%s: received + dropped == attempts (%llu + %llu vs %llu)", name,
          (unsigned long long)st.got, (unsigned long long)dropped, (unsigned long long)n);
    CHECK(st.gap_sum == dropped, "%s: sequence gaps (%llu) == dropped_full (%llu)", name, (unsigned long long)st.gap_sum,
          (unsigned long long)dropped);
    CHECK(atomic_load(&st.r->attempts) == n, "%s: attempts == n", name);
    free(st.r);
}

int main(void)
{
    saros_crc32_init();
    t_sizes();
    t_order();
    t_wrap();
    t_full();
    t_nonblocking();
    t_corrupt();
    t_pairing();
    run_stress(1024, 2000000, 0, "fast-consumer");
    run_stress(64, 2000000, 0, "small-ring");
    run_stress(16, 300000, 500, "slow-consumer");
    printf("test_ring: %d checks, %d failures\n", checks, failures);
    return failures ? 1 : 0;
}

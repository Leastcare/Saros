/* SAROS U7 (C unit tests) + C half of U2 (rejection). Host gcc build. */
#include "../common/saros_wire.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int checks = 0, fails = 0;
#define CHECK(c)                                                          \
    do {                                                                  \
        checks++;                                                         \
        if (!(c)) {                                                       \
            fails++;                                                      \
            fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #c);  \
        }                                                                 \
    } while (0)

static uint64_t le64(const uint8_t *p)
{
    uint64_t v = 0;
    for (int i = 7; i >= 0; i--) v = (v << 8) | p[i];
    return v;
}
static uint32_t le32(const uint8_t *p) { return (uint32_t)p[0] | p[1] << 8 | p[2] << 16 | (uint32_t)p[3] << 24; }
static uint32_t fbits(float f)
{
    uint32_t v;
    memcpy(&v, &f, 4);
    return v;
}

static saros_state_t sample_state(void)
{
    saros_state_t s;
    memset(&s, 0, sizeof s);
    s.sim_step = 0x0102030405060708ull;
    s.sim_time_ns = 0x1112131415161718ull;
    for (int j = 0; j < SAROS_NJ; j++) {
        s.q[j] = 0.1f * (float)(j + 1);
        s.qd[j] = -0.25f * (float)(j + 1);
        s.target[j] = 1.5f - 0.5f * (float)j;
    }
    s.episode_id = 0xA1B2C3D4u;
    s.flags = SAROS_ST_EPISODE_START | SAROS_ST_DEMO_DONE;
    return s;
}

static saros_cmd_t sample_cmd(void)
{
    saros_cmd_t c;
    memset(&c, 0, sizeof c);
    c.cycle = 0x2122232425262728ull;
    c.echo_sim_step = 0x3132333435363738ull;
    c.t_cycle_ns = 0x4142434445464748ull;
    c.loop_overrun_us = 0x51525354u;
    c.missed_state_total = 0x61626364u;
    c.flags = SAROS_CM_HELLO;
    for (int j = 0; j < SAROS_NJ; j++) c.cmd[j] = -1.0f + 0.375f * (float)j;
    return c;
}

static void test_sizes(void)
{
    CHECK(sizeof(struct saros_state_wire) == 100);
    CHECK(sizeof(struct saros_cmd_wire) == 64);
    CHECK(SAROS_STATE_SIZE == 100);
    CHECK(SAROS_CMD_SIZE == 64);
}

static void test_state_layout_and_roundtrip(void)
{
    saros_state_t s = sample_state(), d;
    uint8_t b[SAROS_STATE_SIZE + 8];
    memset(b, 0xEE, sizeof b);
    CHECK(saros_state_encode(&s, b) == 100);
    CHECK(b[100] == 0xEE); /* no write past 100 bytes */
    CHECK(memcmp(b, "SRST", 4) == 0);
    CHECK(le64(b + 4) == s.sim_step);
    CHECK(le64(b + 12) == s.sim_time_ns);
    for (int j = 0; j < SAROS_NJ; j++) {
        CHECK(le32(b + 20 + 4 * j) == fbits(s.q[j]));
        CHECK(le32(b + 44 + 4 * j) == fbits(s.qd[j]));
        CHECK(le32(b + 68 + 4 * j) == fbits(s.target[j]));
    }
    CHECK(le32(b + 92) == s.episode_id);
    CHECK(le32(b + 96) == s.flags);
    CHECK(saros_state_decode(b, 100, &d) == SAROS_OK);
    CHECK(memcmp(&s, &d, sizeof s) == 0);
}

static void test_cmd_layout_and_roundtrip(void)
{
    saros_cmd_t c = sample_cmd(), d;
    uint8_t b[SAROS_CMD_SIZE + 8];
    memset(b, 0xEE, sizeof b);
    CHECK(saros_cmd_encode(&c, b) == 64);
    CHECK(b[64] == 0xEE);
    CHECK(memcmp(b, "SRCM", 4) == 0);
    CHECK(le64(b + 4) == c.cycle);
    CHECK(le64(b + 12) == c.echo_sim_step);
    CHECK(le64(b + 20) == c.t_cycle_ns);
    CHECK(le32(b + 28) == c.loop_overrun_us);
    CHECK(le32(b + 32) == c.missed_state_total);
    CHECK(le32(b + 36) == c.flags);
    for (int j = 0; j < SAROS_NJ; j++) CHECK(le32(b + 40 + 4 * j) == fbits(c.cmd[j]));
    CHECK(saros_cmd_decode(b, 64, &d) == SAROS_OK);
    CHECK(memcmp(&c, &d, sizeof c) == 0);
}

static void test_special_floats_preserved(void)
{
    saros_state_t s = sample_state(), d;
    s.q[0] = NAN;
    s.q[1] = INFINITY;
    s.q[2] = -0.0f;
    s.q[3] = 1e-45f; /* smallest denormal */
    uint32_t snan = 0x7FA5A5A5u; /* signaling NaN: C must preserve the exact bit pattern */
    memcpy(&s.q[4], &snan, 4);
    uint8_t b[SAROS_STATE_SIZE];
    saros_state_encode(&s, b);
    CHECK(le32(b + 20 + 16) == 0x7FA5A5A5u);
    CHECK(saros_state_decode(b, 100, &d) == SAROS_OK);
    for (int j = 0; j < 5; j++) CHECK(fbits(d.q[j]) == fbits(s.q[j]));
}

static void test_rejection(void)
{
    saros_state_t s = sample_state(), d;
    saros_cmd_t c = sample_cmd(), dc;
    uint8_t bs[256], bc[256];
    saros_state_encode(&s, bs);
    saros_cmd_encode(&c, bc);
    /* wrong sizes */
    for (size_t n = 0; n <= 200; n++) {
        if (n != 100) CHECK(saros_state_decode(bs, n, &d) == SAROS_E_SIZE);
        if (n != 64) CHECK(saros_cmd_decode(bc, n, &dc) == SAROS_E_SIZE);
    }
    /* wrong magic: every single-byte corruption of the 4 magic bytes */
    for (int i = 0; i < 4; i++) {
        for (int v = 0; v < 256; v++) {
            uint8_t ts[100];
            memcpy(ts, bs, 100);
            if (ts[i] == (uint8_t)v) continue;
            ts[i] = (uint8_t)v;
            CHECK(saros_state_decode(ts, 100, &d) == SAROS_E_MAGIC);
        }
        for (int v = 0; v < 256; v++) {
            uint8_t tc[64];
            memcpy(tc, bc, 64);
            if (tc[i] == (uint8_t)v) continue;
            tc[i] = (uint8_t)v;
            CHECK(saros_cmd_decode(tc, 64, &dc) == SAROS_E_MAGIC);
        }
    }
    /* swapped magics: a command is not a state and vice versa */
    uint8_t x[100];
    memcpy(x, bs, 100);
    memcpy(x, "SRCM", 4);
    CHECK(saros_state_decode(x, 100, &d) == SAROS_E_MAGIC);
    uint8_t y[64];
    memcpy(y, bc, 64);
    memcpy(y, "SRST", 4);
    CHECK(saros_cmd_decode(y, 64, &dc) == SAROS_E_MAGIC);
    /* NULL arguments */
    CHECK(saros_state_decode(NULL, 100, &d) == SAROS_E_ARG);
    CHECK(saros_state_decode(bs, 100, NULL) == SAROS_E_ARG);
    CHECK(saros_cmd_decode(NULL, 64, &dc) == SAROS_E_ARG);
    CHECK(saros_state_encode(NULL, bs) == SAROS_E_ARG);
    CHECK(saros_cmd_encode(&c, NULL) == SAROS_E_ARG);
}

int main(void)
{
    test_sizes();
    test_state_layout_and_roundtrip();
    test_cmd_layout_and_roundtrip();
    test_special_floats_preserved();
    test_rejection();
    printf("test_wire: %d checks, %d failures\n", checks, fails);
    return fails ? 1 : 0;
}

/* SAROS U7 (C unit tests) for the command filter + clamp. Host gcc build. */
#include "../common/saros_clamp.h"

#include <math.h>
#include <stdio.h>
#include <string.h>

static int checks = 0, fails = 0;
#define CHECK(c)                                                         \
    do {                                                                 \
        checks++;                                                        \
        if (!(c)) {                                                      \
            fails++;                                                     \
            fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #c); \
        }                                                                \
    } while (0)

static const saros_limits_t *L = &SAROS_SO101_LIMITS;

static int vec_eq_bits(const float *a, const float *b) { return memcmp(a, b, SAROS_NJ * sizeof(float)) == 0; }
static int in_limits(const float *v)
{
    for (int j = 0; j < SAROS_NJ; j++)
        if (!(v[j] >= L->lo[j] && v[j] <= L->hi[j])) return 0;
    return 1;
}

static void test_limits_table(void)
{
    const float lo[6] = {-1.91986f, -1.74533f, -1.69f, -1.65806f, -2.74385f, -0.17453f};
    const float hi[6] = {1.91986f, 1.74533f, 1.69f, 1.65806f, 2.84121f, 1.74533f};
    CHECK(memcmp(L->lo, lo, sizeof lo) == 0);
    CHECK(memcmp(L->hi, hi, sizeof hi) == 0);
    CHECK(saros_limits_valid(L) == 1);
    CHECK(saros_filter_sizeof() == 32);
    CHECK(saros_limits_sizeof() == 48);
    saros_limits_t bad = *L;
    bad.lo[2] = 2.0f; /* lo > hi */
    CHECK(saros_limits_valid(&bad) == 0);
    bad = *L;
    bad.hi[0] = NAN;
    CHECK(saros_limits_valid(&bad) == 0);
    bad = *L;
    bad.lo[5] = -INFINITY;
    CHECK(saros_limits_valid(&bad) == 0);
    CHECK(saros_limits_valid(NULL) == 0);
}

static void test_clamp_basic(void)
{
    float in[6], out[6];
    for (int j = 0; j < 6; j++) in[j] = 0.5f * (L->lo[j] + L->hi[j]); /* inside: identity */
    saros_clamp(in, out, L);
    CHECK(vec_eq_bits(in, out));
    for (int j = 0; j < 6; j++) in[j] = 100.0f; /* above: hi */
    saros_clamp(in, out, L);
    CHECK(vec_eq_bits(out, L->hi));
    for (int j = 0; j < 6; j++) in[j] = -100.0f; /* below: lo */
    saros_clamp(in, out, L);
    CHECK(vec_eq_bits(out, L->lo));
    memcpy(in, L->lo, sizeof in); /* exactly on limits: unchanged */
    saros_clamp(in, out, L);
    CHECK(vec_eq_bits(in, out));
    memcpy(in, L->hi, sizeof in);
    saros_clamp(in, out, L);
    CHECK(vec_eq_bits(in, out));
    float big[6] = {3.4e38f, -3.4e38f, 1e-45f, -1e-45f, -0.0f, 0.0f};
    saros_clamp(big, out, L);
    CHECK(in_limits(out));
    CHECK(out[0] == L->hi[0] && out[1] == L->lo[1] && out[2] == 1e-45f && out[3] == -1e-45f);
}

static void test_finite_check(void)
{
    float v[6] = {0, 0, 0, 0, 0, 0};
    CHECK(saros_vec_finite(v) == 1);
    const float bad[3] = {NAN, INFINITY, -INFINITY};
    for (int j = 0; j < 6; j++)
        for (int k = 0; k < 3; k++) {
            float w[6] = {0, 0, 0, 0, 0, 0};
            w[j] = bad[k];
            CHECK(saros_vec_finite(w) == 0);
        }
    CHECK(saros_vec_finite(NULL) == 0);
}

static void test_filter_init(void)
{
    saros_cmd_filter_t f;
    float out[6] = {9, 9, 9, 9, 9, 9}, out0[6];
    memcpy(out0, out, sizeof out);
    memset(&f, 0, sizeof f);
    float t[6] = {0.1f, 0.1f, 0.1f, 0.1f, 0.1f, 0.1f};
    CHECK(saros_filter_apply(&f, t, L, out) == SAROS_CLAMP_E_UNINIT); /* no command before init */
    CHECK(vec_eq_bits(out, out0));                                      /* out untouched */
    const float bad[3] = {NAN, INFINITY, -INFINITY};
    for (int j = 0; j < 6; j++)
        for (int k = 0; k < 3; k++) {
            float q0[6] = {0, 0, 0, 0, 0, 0};
            q0[j] = bad[k];
            CHECK(saros_filter_init(&f, q0, L) == SAROS_CLAMP_E_NONFINITE);
            CHECK(f.initialised == 0);
        }
    float q0[6] = {0.2f, -0.3f, 0.4f, -0.5f, 0.6f, 5.0f}; /* gripper above limit -> clamped hold */
    CHECK(saros_filter_init(&f, q0, L) == SAROS_CLAMP_OK);
    CHECK(f.initialised == 1 && f.rejected_total == 0);
    CHECK(f.hold[0] == 0.2f && f.hold[5] == L->hi[5]);
    CHECK(in_limits(f.hold));
    CHECK(saros_filter_init(NULL, q0, L) == SAROS_CLAMP_E_ARG);
    saros_limits_t badlim = *L;
    badlim.lo[0] = NAN;
    saros_cmd_filter_t g;
    memset(&g, 0, sizeof g);
    CHECK(saros_filter_init(&g, q0, &badlim) == SAROS_CLAMP_E_LIMITS && g.initialised == 0);
}

static void test_filter_reject_and_hold(void)
{
    saros_cmd_filter_t f;
    memset(&f, 0, sizeof f);
    float q0[6] = {0, 0, 0, 0, 0, 0.5f};
    CHECK(saros_filter_init(&f, q0, L) == SAROS_CLAMP_OK);
    float good[6] = {0.3f, -0.2f, 0.5f, 0.1f, -0.4f, 1.0f}, out[6];
    CHECK(saros_filter_apply(&f, good, L, out) == SAROS_CLAMP_OK);
    CHECK(vec_eq_bits(out, good) && vec_eq_bits(f.hold, good));
    const float bad[3] = {NAN, INFINITY, -INFINITY};
    uint32_t expect = 0;
    for (int j = 0; j < 6; j++)
        for (int k = 0; k < 3; k++) {
            float t[6] = {1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f};
            t[j] = bad[k];
            CHECK(saros_filter_apply(&f, t, L, out) == SAROS_CLAMP_REJECTED);
            expect++;
            CHECK(vec_eq_bits(out, good)); /* whole vector rejected: last valid command held */
            CHECK(saros_vec_finite(out));
            CHECK(f.rejected_total == expect);
        }
    float all_nan[6] = {NAN, NAN, NAN, NAN, NAN, NAN};
    CHECK(saros_filter_apply(&f, all_nan, L, out) == SAROS_CLAMP_REJECTED && vec_eq_bits(out, good));
    float over[6] = {9, 9, 9, 9, 9, 9}; /* finite but out of range: clamped, accepted */
    CHECK(saros_filter_apply(&f, over, L, out) == SAROS_CLAMP_OK && vec_eq_bits(out, L->hi));
    CHECK(vec_eq_bits(f.hold, L->hi));
    f.rejected_total = UINT32_MAX; /* saturation, no wrap */
    CHECK(saros_filter_apply(&f, all_nan, L, out) == SAROS_CLAMP_REJECTED && f.rejected_total == UINT32_MAX);
    CHECK(saros_filter_apply(&f, NULL, L, out) == SAROS_CLAMP_E_ARG);
    CHECK(saros_filter_apply(&f, good, L, NULL) == SAROS_CLAMP_E_ARG);
}

int main(void)
{
    test_limits_table();
    test_clamp_basic();
    test_finite_check();
    test_filter_init();
    test_filter_reject_and_hold();
    printf("test_clamp: %d checks, %d failures\n", checks, fails);
    return fails ? 1 : 0;
}

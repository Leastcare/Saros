/* SAROS command filter: see saros_clamp.h. Portable C11 (no OS calls). Do not build with -ffast-math. */
#include "saros_clamp.h"

#include <math.h>
#include <string.h>

#include "saros_limits.h"

const saros_limits_t SAROS_SO101_LIMITS = {SAROS_SO101_LO_INIT, SAROS_SO101_HI_INIT};

int saros_vec_finite(const float v[SAROS_NJ])
{
    if (!v) return 0;
    for (int j = 0; j < SAROS_NJ; j++)
        if (!isfinite(v[j])) return 0;
    return 1;
}

int saros_limits_valid(const saros_limits_t *lim)
{
    if (!lim) return 0;
    for (int j = 0; j < SAROS_NJ; j++)
        if (!isfinite(lim->lo[j]) || !isfinite(lim->hi[j]) || lim->lo[j] > lim->hi[j]) return 0;
    return 1;
}

void saros_clamp(const float in[SAROS_NJ], float out[SAROS_NJ], const saros_limits_t *lim)
{
    for (int j = 0; j < SAROS_NJ; j++) {
        float x = in[j];
        out[j] = x < lim->lo[j] ? lim->lo[j] : (x > lim->hi[j] ? lim->hi[j] : x);
    }
}

int saros_filter_init(saros_cmd_filter_t *f, const float q0[SAROS_NJ], const saros_limits_t *lim)
{
    if (!f || !q0 || !lim) return SAROS_CLAMP_E_ARG;
    if (!saros_limits_valid(lim)) return SAROS_CLAMP_E_LIMITS;
    if (!saros_vec_finite(q0)) return SAROS_CLAMP_E_NONFINITE; /* f unchanged */
    saros_clamp(q0, f->hold, lim);
    f->rejected_total = 0;
    f->initialised = 1;
    return SAROS_CLAMP_OK;
}

int saros_filter_apply(saros_cmd_filter_t *f, const float target[SAROS_NJ], const saros_limits_t *lim,
                       float out[SAROS_NJ])
{
    if (!f || !target || !lim || !out) return SAROS_CLAMP_E_ARG;
    if (!f->initialised) return SAROS_CLAMP_E_UNINIT;
    if (!saros_limits_valid(lim)) return SAROS_CLAMP_E_LIMITS;
    if (!saros_vec_finite(target)) {
        memcpy(out, f->hold, sizeof f->hold);
        if (f->rejected_total != UINT32_MAX) f->rejected_total++;
        return SAROS_CLAMP_REJECTED;
    }
    saros_clamp(target, out, lim);
    memcpy(f->hold, out, sizeof f->hold);
    return SAROS_CLAMP_OK;
}

size_t saros_filter_sizeof(void) { return sizeof(saros_cmd_filter_t); }
size_t saros_limits_sizeof(void) { return sizeof(saros_limits_t); }
const saros_limits_t *saros_so101_limits(void) { return &SAROS_SO101_LIMITS; }

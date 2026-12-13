/*
 * SAROS command filter: non-finite rejection, hold-last-valid, and joint-limit clamp. Portable C11.
 *
 * Rules (approved 13 Dec 2026):
 *  - A six-joint target is rejected as a whole if ANY value is NaN, +Inf or -Inf.
 *  - On rejection the filter outputs the last valid command (hold) and increments a rejection counter.
 *  - The hold value is initialised from a validated initial robot state (all six finite), clamped to limits.
 *  - Until initialised, the filter produces no command (SAROS_CLAMP_E_UNINIT; output untouched).
 *  - The filter never outputs a non-finite value.
 * Scripted targets originate on the host; saros-ctrl runs them through this filter and sends the result.
 */
#ifndef SAROS_CLAMP_H
#define SAROS_CLAMP_H

#include <stddef.h>
#include <stdint.h>

#include "saros_wire.h" /* SAROS_NJ */

typedef struct {
    float lo[SAROS_NJ];
    float hi[SAROS_NJ];
} saros_limits_t;

typedef struct {
    float hold[SAROS_NJ];    /* last valid command sent */
    uint32_t rejected_total; /* saturates at UINT32_MAX */
    uint32_t initialised;    /* 1 after a successful saros_filter_init */
} saros_cmd_filter_t;

/* return codes */
#define SAROS_CLAMP_OK 0
#define SAROS_CLAMP_REJECTED 1         /* target rejected; out = hold; counter incremented */
#define SAROS_CLAMP_E_NONFINITE (-10)  /* init state not finite; filter stays uninitialised */
#define SAROS_CLAMP_E_UNINIT (-11)     /* filter not initialised; out untouched */
#define SAROS_CLAMP_E_ARG (-12)        /* NULL argument */
#define SAROS_CLAMP_E_LIMITS (-13)     /* limits not finite or lo > hi */

/* SO-101 limits from saros_limits.h (MJCF ctrlrange) */
extern const saros_limits_t SAROS_SO101_LIMITS;

/* 1 if all limits are finite and lo <= hi for every joint, else 0 */
int saros_limits_valid(const saros_limits_t *lim);

/* 1 if all SAROS_NJ values are finite, else 0 */
int saros_vec_finite(const float v[SAROS_NJ]);

/* out[j] = min(max(in[j], lo[j]), hi[j]). Precondition: in is finite (use the filter for untrusted input). */
void saros_clamp(const float in[SAROS_NJ], float out[SAROS_NJ], const saros_limits_t *lim);

/* Initialise hold from a validated robot state q0 (clamped to limits). */
int saros_filter_init(saros_cmd_filter_t *f, const float q0[SAROS_NJ], const saros_limits_t *lim);

/* Filter one target: OK (out = clamp(target), hold updated) or REJECTED (out = hold, counter++). */
int saros_filter_apply(saros_cmd_filter_t *f, const float target[SAROS_NJ], const saros_limits_t *lim,
                       float out[SAROS_NJ]);

/* for ctypes layout checks in host tests */
size_t saros_filter_sizeof(void);
size_t saros_limits_sizeof(void);
const saros_limits_t *saros_so101_limits(void);

#endif

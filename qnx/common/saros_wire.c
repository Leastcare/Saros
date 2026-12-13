/* SAROS wire format v1: explicit little-endian encode/decode. See saros_wire.h. Portable C11. */
#include "saros_wire.h"

#include <string.h>

static void put_u32(uint8_t *p, uint32_t v)
{
    p[0] = (uint8_t)v;
    p[1] = (uint8_t)(v >> 8);
    p[2] = (uint8_t)(v >> 16);
    p[3] = (uint8_t)(v >> 24);
}

static void put_u64(uint8_t *p, uint64_t v)
{
    put_u32(p, (uint32_t)v);
    put_u32(p + 4, (uint32_t)(v >> 32));
}

static void put_f32(uint8_t *p, float f)
{
    uint32_t v;
    memcpy(&v, &f, sizeof v); /* bit pattern preserved, including NaN payloads */
    put_u32(p, v);
}

static uint32_t get_u32(const uint8_t *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static uint64_t get_u64(const uint8_t *p)
{
    return (uint64_t)get_u32(p) | ((uint64_t)get_u32(p + 4) << 32);
}

static float get_f32(const uint8_t *p)
{
    uint32_t v = get_u32(p);
    float f;
    memcpy(&f, &v, sizeof f);
    return f;
}

#define OFF(t, f) offsetof(struct t, f)

int saros_state_encode(const saros_state_t *s, uint8_t out[SAROS_STATE_SIZE])
{
    if (!s || !out) return SAROS_E_ARG;
    memcpy(out, SAROS_STATE_MAGIC, 4);
    put_u64(out + OFF(saros_state_wire, sim_step), s->sim_step);
    put_u64(out + OFF(saros_state_wire, sim_time_ns), s->sim_time_ns);
    for (int j = 0; j < SAROS_NJ; j++) {
        put_f32(out + OFF(saros_state_wire, q) + 4 * j, s->q[j]);
        put_f32(out + OFF(saros_state_wire, qd) + 4 * j, s->qd[j]);
        put_f32(out + OFF(saros_state_wire, target) + 4 * j, s->target[j]);
    }
    put_u32(out + OFF(saros_state_wire, episode_id), s->episode_id);
    put_u32(out + OFF(saros_state_wire, flags), s->flags);
    return (int)SAROS_STATE_SIZE;
}

int saros_state_decode(const uint8_t *buf, size_t len, saros_state_t *s)
{
    if (!buf || !s) return SAROS_E_ARG;
    if (len != SAROS_STATE_SIZE) return SAROS_E_SIZE;
    if (memcmp(buf, SAROS_STATE_MAGIC, 4) != 0) return SAROS_E_MAGIC;
    s->sim_step = get_u64(buf + OFF(saros_state_wire, sim_step));
    s->sim_time_ns = get_u64(buf + OFF(saros_state_wire, sim_time_ns));
    for (int j = 0; j < SAROS_NJ; j++) {
        s->q[j] = get_f32(buf + OFF(saros_state_wire, q) + 4 * j);
        s->qd[j] = get_f32(buf + OFF(saros_state_wire, qd) + 4 * j);
        s->target[j] = get_f32(buf + OFF(saros_state_wire, target) + 4 * j);
    }
    s->episode_id = get_u32(buf + OFF(saros_state_wire, episode_id));
    s->flags = get_u32(buf + OFF(saros_state_wire, flags));
    return SAROS_OK;
}

int saros_cmd_encode(const saros_cmd_t *c, uint8_t out[SAROS_CMD_SIZE])
{
    if (!c || !out) return SAROS_E_ARG;
    memcpy(out, SAROS_CMD_MAGIC, 4);
    put_u64(out + OFF(saros_cmd_wire, cycle), c->cycle);
    put_u64(out + OFF(saros_cmd_wire, echo_sim_step), c->echo_sim_step);
    put_u64(out + OFF(saros_cmd_wire, t_cycle_ns), c->t_cycle_ns);
    put_u32(out + OFF(saros_cmd_wire, loop_overrun_us), c->loop_overrun_us);
    put_u32(out + OFF(saros_cmd_wire, missed_state_total), c->missed_state_total);
    put_u32(out + OFF(saros_cmd_wire, flags), c->flags);
    for (int j = 0; j < SAROS_NJ; j++) put_f32(out + OFF(saros_cmd_wire, cmd) + 4 * j, c->cmd[j]);
    return (int)SAROS_CMD_SIZE;
}

int saros_cmd_decode(const uint8_t *buf, size_t len, saros_cmd_t *c)
{
    if (!buf || !c) return SAROS_E_ARG;
    if (len != SAROS_CMD_SIZE) return SAROS_E_SIZE;
    if (memcmp(buf, SAROS_CMD_MAGIC, 4) != 0) return SAROS_E_MAGIC;
    c->cycle = get_u64(buf + OFF(saros_cmd_wire, cycle));
    c->echo_sim_step = get_u64(buf + OFF(saros_cmd_wire, echo_sim_step));
    c->t_cycle_ns = get_u64(buf + OFF(saros_cmd_wire, t_cycle_ns));
    c->loop_overrun_us = get_u32(buf + OFF(saros_cmd_wire, loop_overrun_us));
    c->missed_state_total = get_u32(buf + OFF(saros_cmd_wire, missed_state_total));
    c->flags = get_u32(buf + OFF(saros_cmd_wire, flags));
    for (int j = 0; j < SAROS_NJ; j++) c->cmd[j] = get_f32(buf + OFF(saros_cmd_wire, cmd) + 4 * j);
    return SAROS_OK;
}

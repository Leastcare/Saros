/* SAROS v0.2 SPSC recorder ring. See saros_ring.h for ownership and memory-ordering rules. */
#include "saros_ring.h"
#include <string.h>

static uint32_t crc_table[256];
static int crc_ready = 0;

void saros_crc32_init(void)
{
    if (crc_ready) return;
    for (uint32_t i = 0; i < 256; i++) {
        uint32_t c = i;
        for (int k = 0; k < 8; k++) c = (c & 1u) ? 0xEDB88320u ^ (c >> 1) : c >> 1;
        crc_table[i] = c;
    }
    crc_ready = 1;
}

uint32_t saros_crc32_cont(uint32_t prev, const void *data, size_t n)
{
    if (!crc_ready) saros_crc32_init();
    const uint8_t *p = (const uint8_t *)data;
    uint32_t c = prev ^ 0xFFFFFFFFu;
    for (size_t i = 0; i < n; i++) c = crc_table[(c ^ p[i]) & 0xFFu] ^ (c >> 8);
    return c ^ 0xFFFFFFFFu;
}

uint32_t saros_crc32(const void *data, size_t n)
{
    return saros_crc32_cont(0u, data, n);
}

uint32_t saros_rec_crc(const saros_rec_t *r)
{
    return saros_crc32(r, offsetof(saros_rec_t, crc32));
}

static int pow2_ok(uint32_t cap)
{
    return cap >= 2 && cap <= SAROS_RING_MAX_CAP && (cap & (cap - 1)) == 0;
}

size_t saros_ring_bytes(uint32_t capacity)
{
    if (!pow2_ok(capacity)) return 0;
    return sizeof(saros_ring_t) + (size_t)capacity * sizeof(saros_rec_t);
}

int saros_ring_init(saros_ring_t *r, size_t bytes, uint32_t capacity)
{
    size_t need = saros_ring_bytes(capacity);
    if (!r || need == 0 || bytes < need) return SAROS_RING_E_ARG;
    saros_crc32_init();
    memset(r, 0, need);
    r->magic = SAROS_RING_MAGIC;
    r->version = SAROS_RING_VERSION;
    r->rec_size = (uint32_t)sizeof(saros_rec_t);
    r->capacity = capacity;
    r->shm_bytes = (uint64_t)bytes;
    r->rec_pid = r->rec_chid = -1;
    atomic_init(&r->head, 0);
    atomic_init(&r->tail, 0);
    atomic_init(&r->attempts, 0);
    atomic_init(&r->dropped_full, 0);
    atomic_init(&r->notify_ok, 0);
    atomic_init(&r->notify_fail, 0);
    atomic_init(&r->pair_errors, 0);
    atomic_init(&r->final_actions, 0);
    atomic_init(&r->producer_attached, 0);
    atomic_init(&r->producer_done, 0);
    atomic_init(&r->ready, 0);
    return SAROS_RING_OK;
}

void saros_ring_set_ready(saros_ring_t *r, int32_t pid, int32_t chid, int32_t prio)
{
    r->rec_pid = pid;
    r->rec_chid = chid;
    r->rec_prio = prio;
    atomic_store_explicit(&r->ready, 1u, memory_order_release);
}

int saros_ring_check(const saros_ring_t *r, size_t bytes)
{
    if (!r || bytes < sizeof(saros_ring_t)) return SAROS_RING_E_HDR;
    if (atomic_load_explicit((_Atomic uint32_t *)&r->ready, memory_order_acquire) != 1u) return SAROS_RING_E_HDR;
    if (r->magic != SAROS_RING_MAGIC || r->version != SAROS_RING_VERSION || r->rec_size != sizeof(saros_rec_t))
        return SAROS_RING_E_HDR;
    size_t need = saros_ring_bytes(r->capacity);
    if (need == 0 || bytes < need || r->shm_bytes != (uint64_t)bytes) return SAROS_RING_E_HDR;
    return SAROS_RING_OK;
}

int saros_rec_fill(saros_rec_t *out, const saros_cmd_t *c, const saros_state_t *s, uint32_t filter_rc)
{
    if (!out || !c || !s) return SAROS_RING_E_ARG;
    if (c->echo_sim_step != s->sim_step) return SAROS_RING_E_PAIR; /* exact pairing or no record */
    memset(out, 0, sizeof *out);
    out->magic = SAROS_REC_MAGIC;
    out->version = SAROS_REC_VERSION;
    out->cycle = c->cycle;
    out->echo_sim_step = c->echo_sim_step;
    out->t_cycle_ns = c->t_cycle_ns;
    out->obs_sim_time_ns = s->sim_time_ns;
    memcpy(out->obs_q, s->q, sizeof out->obs_q);
    memcpy(out->obs_qd, s->qd, sizeof out->obs_qd);
    memcpy(out->obs_target, s->target, sizeof out->obs_target);
    out->obs_episode_id = s->episode_id;
    out->obs_flags = s->flags;
    memcpy(out->action, c->cmd, sizeof out->action);
    out->loop_overrun_us = c->loop_overrun_us;
    out->missed_state_total = c->missed_state_total;
    out->filter_rc = filter_rc;
    return SAROS_RING_OK;
}

int saros_ring_push(saros_ring_t *r, saros_rec_t *rec)
{
    const uint64_t seq = atomic_load_explicit(&r->attempts, memory_order_relaxed);
    atomic_store_explicit(&r->attempts, seq + 1, memory_order_relaxed);
    rec->seq = seq;
    rec->crc32 = saros_rec_crc(rec);
    const uint64_t h = atomic_load_explicit(&r->head, memory_order_relaxed);   /* own index */
    const uint64_t t = atomic_load_explicit(&r->tail, memory_order_acquire);   /* consumer finished slot t-1 */
    if (h - t >= r->capacity) {
        atomic_store_explicit(&r->dropped_full, atomic_load_explicit(&r->dropped_full, memory_order_relaxed) + 1,
                              memory_order_relaxed);
        return SAROS_RING_FULL; /* never wait for the consumer */
    }
    memcpy(&r->slots[h & (r->capacity - 1)], rec, sizeof *rec);
    atomic_store_explicit(&r->head, h + 1, memory_order_release); /* publish */
    return SAROS_RING_OK;
}

int saros_ring_pop(saros_ring_t *r, saros_rec_t *out)
{
    const uint64_t t = atomic_load_explicit(&r->tail, memory_order_relaxed);   /* own index */
    const uint64_t h = atomic_load_explicit(&r->head, memory_order_acquire);   /* sees record bytes */
    if (t == h) return SAROS_RING_EMPTY;
    memcpy(out, &r->slots[t & (r->capacity - 1)], sizeof *out);
    atomic_store_explicit(&r->tail, t + 1, memory_order_release); /* slot free for the producer */
    if (out->magic != SAROS_REC_MAGIC || out->version != SAROS_REC_VERSION || out->crc32 != saros_rec_crc(out))
        return SAROS_RING_BADREC;
    return SAROS_RING_OK;
}

uint64_t saros_ring_used(saros_ring_t *r)
{
    return atomic_load_explicit(&r->head, memory_order_acquire) - atomic_load_explicit(&r->tail, memory_order_relaxed);
}

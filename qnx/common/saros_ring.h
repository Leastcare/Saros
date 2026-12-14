/*
 * SAROS v0.2 recorder ring: single-producer / single-consumer (SPSC) ring of fixed-size records in shared memory.
 * Portable C11 (<stdatomic.h>); no OS calls. Used by saros-ctrl (producer), saros-rec (consumer) and host tests.
 *
 * Ownership and memory ordering
 *   - head: written ONLY by the producer. tail: written ONLY by the consumer. Both are monotonically increasing
 *     64-bit counters (never wrap in practice); slot index = counter & (capacity - 1), capacity a power of two.
 *   - Producer owns slots [head, tail + capacity); consumer owns slots [tail, head).
 *   - Producer: write the record into slot head, then atomic_store(head + 1, release).
 *     Consumer: atomic_load(head, acquire), copy slot tail, then atomic_store(tail + 1, release).
 *     The producer loads tail with acquire before reusing a slot, so it never overwrites a slot that is still
 *     being copied. The release/acquire pairs make the record bytes visible before the index that publishes them.
 *   - 64-bit atomics must be lock-free (address-free) to be valid across processes: checked at compile time.
 *
 * Non-blocking producer (the controller): saros_ring_push() never waits, spins or calls the OS. If the ring is
 * full the record is DROPPED and counted (dropped_full). Every push attempt gets a sequence number
 * (attempts counter), so the consumer can prove completeness: received + dropped == attempts, and the
 * sequence gaps it sees must add up to dropped_full.
 *
 * Integrity: the producer stores a CRC-32 (IEEE 802.3, same as zlib.crc32) over the record bytes before crc32.
 *
 * Pairing: a record holds the action AND a copy of the observation (state packet) it was computed from;
 * saros_rec_fill() refuses to build a record unless cmd->echo_sim_step == state->sim_step.
 */
#ifndef SAROS_RING_H
#define SAROS_RING_H
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>
#include "saros_wire.h"

_Static_assert(ATOMIC_LLONG_LOCK_FREE == 2, "64-bit atomics must be always lock-free for cross-process use");

#define SAROS_RING_MAGIC 0x474E5253u /* "SRNG" little-endian */
#define SAROS_RING_VERSION 1u
#define SAROS_REC_MAGIC 0x43455253u /* "SREC" little-endian */
#define SAROS_REC_VERSION 1u
#define SAROS_RING_DEFAULT_CAP 1024u
#define SAROS_RING_MAX_CAP (1u << 20)

/* return codes */
#define SAROS_RING_OK 0
#define SAROS_RING_FULL 1    /* push: ring full, record dropped and counted */
#define SAROS_RING_EMPTY 2   /* pop: nothing to read */
#define SAROS_RING_BADREC 3  /* pop: record failed magic/version/CRC check (still consumed, counted) */
#define SAROS_RING_E_ARG (-1)
#define SAROS_RING_E_PAIR (-2) /* fill: cmd->echo_sim_step != state->sim_step */
#define SAROS_RING_E_HDR (-3)  /* check: bad header / size */

/* one recorded control cycle: the action and the observation it was computed from (168 bytes, no padding) */
typedef struct {
    uint32_t magic;           /* SAROS_REC_MAGIC */
    uint32_t version;         /* SAROS_REC_VERSION */
    uint64_t seq;             /* producer sequence number of this push attempt (0, 1, 2, ...) */
    uint64_t cycle;           /* controller cycle (== SRCM.cycle) */
    uint64_t echo_sim_step;   /* sim_step of the observation below (== SRCM.echo_sim_step): pairing key */
    uint64_t t_cycle_ns;      /* guest CLOCK_MONOTONIC at cycle start (== SRCM.t_cycle_ns) */
    uint64_t obs_sim_time_ns; /* observation: SRST.sim_time_ns */
    float obs_q[SAROS_NJ];      /* observation: SRST.q */
    float obs_qd[SAROS_NJ];     /* observation: SRST.qd */
    float obs_target[SAROS_NJ]; /* observation: SRST.target (host scripted target) */
    uint32_t obs_episode_id;
    uint32_t obs_flags;
    float action[SAROS_NJ];   /* command sent (== SRCM.cmd, clamped) */
    uint32_t loop_overrun_us; /* == SRCM.loop_overrun_us */
    uint32_t missed_state_total;
    uint32_t filter_rc;       /* saros_filter_apply result: 0 OK, 1 target rejected (held) */
    uint32_t crc32;           /* CRC-32 of bytes [0, offsetof(crc32)) */
} saros_rec_t;

_Static_assert(sizeof(saros_rec_t) == 168, "record must be 168 bytes");
_Static_assert(offsetof(saros_rec_t, seq) == 8, "rec seq offset");
_Static_assert(offsetof(saros_rec_t, cycle) == 16, "rec cycle offset");
_Static_assert(offsetof(saros_rec_t, echo_sim_step) == 24, "rec echo offset");
_Static_assert(offsetof(saros_rec_t, t_cycle_ns) == 32, "rec t offset");
_Static_assert(offsetof(saros_rec_t, obs_sim_time_ns) == 40, "rec sim_time offset");
_Static_assert(offsetof(saros_rec_t, obs_q) == 48, "rec q offset");
_Static_assert(offsetof(saros_rec_t, obs_qd) == 72, "rec qd offset");
_Static_assert(offsetof(saros_rec_t, obs_target) == 96, "rec target offset");
_Static_assert(offsetof(saros_rec_t, obs_episode_id) == 120, "rec episode offset");
_Static_assert(offsetof(saros_rec_t, obs_flags) == 124, "rec flags offset");
_Static_assert(offsetof(saros_rec_t, action) == 128, "rec action offset");
_Static_assert(offsetof(saros_rec_t, loop_overrun_us) == 152, "rec overrun offset");
_Static_assert(offsetof(saros_rec_t, missed_state_total) == 156, "rec missed offset");
_Static_assert(offsetof(saros_rec_t, filter_rc) == 160, "rec filter_rc offset");
_Static_assert(offsetof(saros_rec_t, crc32) == 164, "rec crc offset");

#define SAROS_CACHELINE 64

/* shared-memory ring header followed by `capacity` records */
typedef struct {
    /* line 0: set by the consumer (recorder) before it publishes ready; read-only for the producer */
    uint32_t magic, version, rec_size, capacity;
    int32_t rec_pid, rec_chid; /* recorder process and its pulse channel */
    int32_t rec_prio;          /* recorder priority; also used as the notification pulse priority */
    uint32_t pad0;
    uint64_t shm_bytes;
    _Atomic uint32_t ready;    /* 1 = header valid, recorder listening (store release / load acquire) */
    uint8_t pad1[SAROS_CACHELINE - 44];
    /* line 1: producer index */
    _Atomic uint64_t head;
    uint8_t pad2[SAROS_CACHELINE - 8];
    /* line 2: consumer index */
    _Atomic uint64_t tail;
    uint8_t pad3[SAROS_CACHELINE - 8];
    /* line 3: producer-only counters (relaxed stores by the producer; consumer reads) */
    _Atomic uint64_t attempts;     /* push attempts == next seq */
    _Atomic uint64_t dropped_full; /* pushes refused because the ring was full */
    _Atomic uint64_t notify_ok;    /* MsgSendPulse successes */
    _Atomic uint64_t notify_fail;  /* MsgSendPulse failures (record still in the ring) */
    _Atomic uint64_t pair_errors;  /* records not built because echo_sim_step != state sim_step */
    _Atomic uint64_t final_actions;/* controller actions_sent at exit */
    _Atomic uint32_t producer_attached;
    _Atomic uint32_t producer_done; /* 1 = controller finished; written last with release */
    uint8_t pad4[SAROS_CACHELINE - 56];
    saros_rec_t slots[];
} saros_ring_t;

_Static_assert(offsetof(saros_ring_t, head) == 64, "head on its own cache line");
_Static_assert(offsetof(saros_ring_t, tail) == 128, "tail on its own cache line");
_Static_assert(offsetof(saros_ring_t, attempts) == 192, "counters line");
_Static_assert(offsetof(saros_ring_t, slots) == 256, "slots start");

/* CRC-32 (IEEE, reflected 0xEDB88320, init/xorout 0xFFFFFFFF); table built on first call (call once at start-up) */
void saros_crc32_init(void);
uint32_t saros_crc32(const void *data, size_t n);
uint32_t saros_crc32_cont(uint32_t prev, const void *data, size_t n); /* == zlib.crc32(data, prev) */
uint32_t saros_rec_crc(const saros_rec_t *r);

/* recorder output file: header, records (saros_rec_t as received), trailer. Little-endian, no padding. */
typedef struct {
    char magic[4];      /* "SRRF" */
    uint32_t version;   /* 1 */
    uint32_t rec_size;  /* 168 */
    uint32_t capacity;  /* ring capacity */
    uint32_t rec_prio;
    uint32_t poll_ms;
    uint64_t start_ns;  /* guest CLOCK_MONOTONIC when the recorder became ready */
    uint8_t reserved[32];
} saros_recfile_hdr_t;
typedef struct {
    char magic[4];      /* "SRRT" */
    uint32_t version;   /* 1 */
    uint64_t records_written, bad_records, seq_gaps, order_errors;
    uint64_t attempts, dropped_full, notify_ok, notify_fail, pair_errors, final_actions;
    uint64_t pulses_notify, pulses_timer, max_batch, write_errors;
    uint32_t producer_done;
    uint32_t file_crc32; /* CRC-32 of every file byte before this field */
} saros_recfile_trl_t;
_Static_assert(sizeof(saros_recfile_hdr_t) == 64, "file header 64 bytes");
_Static_assert(sizeof(saros_recfile_trl_t) == 128, "file trailer 128 bytes");
_Static_assert(offsetof(saros_recfile_trl_t, file_crc32) == 124, "trailer crc offset");

size_t saros_ring_bytes(uint32_t capacity);  /* 0 if capacity is not a power of two in [2, MAX] */
/* consumer: initialise a zeroed region of `bytes` (>= saros_ring_bytes(cap)); ready stays 0 */
int saros_ring_init(saros_ring_t *r, size_t bytes, uint32_t capacity);
void saros_ring_set_ready(saros_ring_t *r, int32_t pid, int32_t chid, int32_t prio);
/* producer: validate a mapped header (magic, version, sizes, ready); 0 OK else SAROS_RING_E_HDR */
int saros_ring_check(const saros_ring_t *r, size_t bytes);

/* build a record from the command that was sent and the observation it was computed from */
int saros_rec_fill(saros_rec_t *out, const saros_cmd_t *c, const saros_state_t *s, uint32_t filter_rc);
/* producer: assigns seq, computes CRC, copies into the ring. Never blocks. OK or FULL (dropped). */
int saros_ring_push(saros_ring_t *r, saros_rec_t *rec);
/* consumer: OK (valid record copied), EMPTY, or BADREC (copied, consumed, failed integrity check) */
int saros_ring_pop(saros_ring_t *r, saros_rec_t *out);
uint64_t saros_ring_used(saros_ring_t *r); /* head - tail (consumer view) */

#endif

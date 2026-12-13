/*
 * SAROS wire format v1 (UDP packets between the host simulator and saros-ctrl).
 * Portable C11: no QNX- or OS-specific calls. Built for QNX (qcc) and for host unit tests (gcc).
 *
 * All multi-byte fields are little-endian. Packets are encoded/decoded explicitly byte by byte,
 * so the result does not depend on compiler struct layout or host endianness. The packed
 * structs below document the layout and pin every offset with _Static_assert.
 *
 * SRST  state packet,   simulator -> saros-ctrl, exactly 100 bytes
 * SRCM  command packet, saros-ctrl -> simulator, exactly  64 bytes
 *
 * Scripted targets originate on the host (in the state packet). saros-ctrl clamps them to the
 * SO-101 joint limits and sends them back as the command.
 */
#ifndef SAROS_WIRE_H
#define SAROS_WIRE_H

#include <stddef.h>
#include <stdint.h>

#define SAROS_NJ 6 /* SO-101 joints: shoulder_pan, shoulder_lift, elbow_flex, wrist_flex, wrist_roll, gripper */

#define SAROS_STATE_SIZE 100u
#define SAROS_CMD_SIZE 64u

/* magic bytes on the wire, in order */
#define SAROS_STATE_MAGIC "SRST"
#define SAROS_CMD_MAGIC "SRCM"

/* SRST flags */
#define SAROS_ST_EPISODE_START 0x1u
#define SAROS_ST_EPISODE_END 0x2u
#define SAROS_ST_DEMO_DONE 0x4u

/* SRCM flags */
#define SAROS_CM_HELLO 0x1u    /* no action; asks the simulator for its current state */
#define SAROS_CM_SHUTDOWN 0x2u /* controller is stopping */

/* decode results */
#define SAROS_OK 0
#define SAROS_E_SIZE (-1)  /* length is not exactly the packet size */
#define SAROS_E_MAGIC (-2) /* magic bytes do not match */
#define SAROS_E_ARG (-3)   /* NULL argument */

/* in-memory representations */
typedef struct {
    uint64_t sim_step;
    uint64_t sim_time_ns;
    float q[SAROS_NJ];      /* joint positions, rad */
    float qd[SAROS_NJ];     /* joint velocities, rad/s */
    float target[SAROS_NJ]; /* scripted target for the next step, rad (host-generated) */
    uint32_t episode_id;
    uint32_t flags;
} saros_state_t;

typedef struct {
    uint64_t cycle;         /* controller cycle number */
    uint64_t echo_sim_step; /* sim_step of the state this command was computed from */
    uint64_t t_cycle_ns;    /* guest CLOCK_MONOTONIC at cycle start */
    uint32_t loop_overrun_us;
    uint32_t missed_state_total;
    uint32_t flags;
    float cmd[SAROS_NJ]; /* clamped joint targets, rad */
} saros_cmd_t;

/* wire layout (documentation + compile-time offset checks; not used for I/O) */
struct saros_state_wire {
    char magic[4];
    uint64_t sim_step;
    uint64_t sim_time_ns;
    float q[SAROS_NJ];
    float qd[SAROS_NJ];
    float target[SAROS_NJ];
    uint32_t episode_id;
    uint32_t flags;
} __attribute__((packed));

struct saros_cmd_wire {
    char magic[4];
    uint64_t cycle;
    uint64_t echo_sim_step;
    uint64_t t_cycle_ns;
    uint32_t loop_overrun_us;
    uint32_t missed_state_total;
    uint32_t flags;
    float cmd[SAROS_NJ];
} __attribute__((packed));

_Static_assert(sizeof(float) == 4, "float must be 32-bit IEEE 754");
_Static_assert(sizeof(struct saros_state_wire) == SAROS_STATE_SIZE, "SRST must be 100 bytes");
_Static_assert(sizeof(struct saros_cmd_wire) == SAROS_CMD_SIZE, "SRCM must be 64 bytes");
_Static_assert(offsetof(struct saros_state_wire, sim_step) == 4, "SRST sim_step offset");
_Static_assert(offsetof(struct saros_state_wire, sim_time_ns) == 12, "SRST sim_time_ns offset");
_Static_assert(offsetof(struct saros_state_wire, q) == 20, "SRST q offset");
_Static_assert(offsetof(struct saros_state_wire, qd) == 44, "SRST qd offset");
_Static_assert(offsetof(struct saros_state_wire, target) == 68, "SRST target offset");
_Static_assert(offsetof(struct saros_state_wire, episode_id) == 92, "SRST episode_id offset");
_Static_assert(offsetof(struct saros_state_wire, flags) == 96, "SRST flags offset");
_Static_assert(offsetof(struct saros_cmd_wire, cycle) == 4, "SRCM cycle offset");
_Static_assert(offsetof(struct saros_cmd_wire, echo_sim_step) == 12, "SRCM echo_sim_step offset");
_Static_assert(offsetof(struct saros_cmd_wire, t_cycle_ns) == 20, "SRCM t_cycle_ns offset");
_Static_assert(offsetof(struct saros_cmd_wire, loop_overrun_us) == 28, "SRCM loop_overrun_us offset");
_Static_assert(offsetof(struct saros_cmd_wire, missed_state_total) == 32, "SRCM missed_state_total offset");
_Static_assert(offsetof(struct saros_cmd_wire, flags) == 36, "SRCM flags offset");
_Static_assert(offsetof(struct saros_cmd_wire, cmd) == 40, "SRCM cmd offset");

/* encode: writes exactly SAROS_*_SIZE bytes to out; returns that size, or SAROS_E_ARG */
int saros_state_encode(const saros_state_t *s, uint8_t out[SAROS_STATE_SIZE]);
int saros_cmd_encode(const saros_cmd_t *c, uint8_t out[SAROS_CMD_SIZE]);

/* decode: len must equal the packet size and the magic must match; returns SAROS_OK or SAROS_E_* */
int saros_state_decode(const uint8_t *buf, size_t len, saros_state_t *s);
int saros_cmd_decode(const uint8_t *buf, size_t len, saros_cmd_t *c);

#endif

/*
 * SAROS U3 helper (host build only): encode/decode packets with the C implementation for the
 * cross-language test. Reads commands from stdin, one per line; floats are 8-hex-digit IEEE 754 bit patterns.
 *   ES sim_step sim_time_ns q*6 qd*6 target*6 episode_id flags      -> prints hex of the SRST packet
 *   EC cycle echo_sim_step t_cycle_ns overrun missed flags cmd*6      -> prints hex of the SRCM packet
 *   DS <hex> / DC <hex>  -> prints "OK <fields in the same order>" or "ERR <code>"
 */
#include "../common/saros_wire.h"

#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static float bits_to_f(const char *t)
{
    uint32_t v = (uint32_t)strtoul(t, NULL, 16);
    float f;
    memcpy(&f, &v, 4);
    return f;
}
static uint32_t f_to_bits(float f)
{
    uint32_t v;
    memcpy(&v, &f, 4);
    return v;
}
static void print_hex(const uint8_t *b, size_t n)
{
    for (size_t i = 0; i < n; i++) printf("%02x", b[i]);
    printf("\n");
}
static size_t parse_hex(const char *h, uint8_t *out, size_t max)
{
    size_t n = 0;
    while (h[0] && h[1] && n < max) {
        char t[3] = {h[0], h[1], 0};
        out[n++] = (uint8_t)strtoul(t, NULL, 16);
        h += 2;
    }
    return n;
}

int main(void)
{
    char line[4096];
    while (fgets(line, sizeof line, stdin)) {
        char *tok[64];
        int nt = 0;
        for (char *p = strtok(line, " \t\r\n"); p && nt < 64; p = strtok(NULL, " \t\r\n")) tok[nt++] = p;
        if (nt == 0) continue;
        if (!strcmp(tok[0], "ES") && nt == 1 + 2 + 18 + 2) {
            saros_state_t s;
            int k = 1;
            s.sim_step = strtoull(tok[k++], NULL, 10);
            s.sim_time_ns = strtoull(tok[k++], NULL, 10);
            for (int j = 0; j < SAROS_NJ; j++) s.q[j] = bits_to_f(tok[k++]);
            for (int j = 0; j < SAROS_NJ; j++) s.qd[j] = bits_to_f(tok[k++]);
            for (int j = 0; j < SAROS_NJ; j++) s.target[j] = bits_to_f(tok[k++]);
            s.episode_id = (uint32_t)strtoul(tok[k++], NULL, 10);
            s.flags = (uint32_t)strtoul(tok[k++], NULL, 10);
            uint8_t b[SAROS_STATE_SIZE];
            saros_state_encode(&s, b);
            print_hex(b, sizeof b);
        } else if (!strcmp(tok[0], "EC") && nt == 1 + 6 + 6) {
            saros_cmd_t c;
            int k = 1;
            c.cycle = strtoull(tok[k++], NULL, 10);
            c.echo_sim_step = strtoull(tok[k++], NULL, 10);
            c.t_cycle_ns = strtoull(tok[k++], NULL, 10);
            c.loop_overrun_us = (uint32_t)strtoul(tok[k++], NULL, 10);
            c.missed_state_total = (uint32_t)strtoul(tok[k++], NULL, 10);
            c.flags = (uint32_t)strtoul(tok[k++], NULL, 10);
            for (int j = 0; j < SAROS_NJ; j++) c.cmd[j] = bits_to_f(tok[k++]);
            uint8_t b[SAROS_CMD_SIZE];
            saros_cmd_encode(&c, b);
            print_hex(b, sizeof b);
        } else if (!strcmp(tok[0], "DS") && (nt == 1 || nt == 2)) { /* nt == 1: empty (0-byte) packet */
            uint8_t b[512];
            size_t n = nt == 2 ? parse_hex(tok[1], b, sizeof b) : 0;
            saros_state_t s;
            int rc = saros_state_decode(b, n, &s);
            if (rc != SAROS_OK) {
                printf("ERR %d\n", rc);
                continue;
            }
            printf("OK %" PRIu64 " %" PRIu64, s.sim_step, s.sim_time_ns);
            for (int j = 0; j < SAROS_NJ; j++) printf(" %08" PRIx32, f_to_bits(s.q[j]));
            for (int j = 0; j < SAROS_NJ; j++) printf(" %08" PRIx32, f_to_bits(s.qd[j]));
            for (int j = 0; j < SAROS_NJ; j++) printf(" %08" PRIx32, f_to_bits(s.target[j]));
            printf(" %" PRIu32 " %" PRIu32 "\n", s.episode_id, s.flags);
        } else if (!strcmp(tok[0], "DC") && (nt == 1 || nt == 2)) { /* nt == 1: empty (0-byte) packet */
            uint8_t b[512];
            size_t n = nt == 2 ? parse_hex(tok[1], b, sizeof b) : 0;
            saros_cmd_t c;
            int rc = saros_cmd_decode(b, n, &c);
            if (rc != SAROS_OK) {
                printf("ERR %d\n", rc);
                continue;
            }
            printf("OK %" PRIu64 " %" PRIu64 " %" PRIu64 " %" PRIu32 " %" PRIu32 " %" PRIu32, c.cycle, c.echo_sim_step,
                   c.t_cycle_ns, c.loop_overrun_us, c.missed_state_total, c.flags);
            for (int j = 0; j < SAROS_NJ; j++) printf(" %08" PRIx32, f_to_bits(c.cmd[j]));
            printf("\n");
        } else {
            printf("BADLINE\n");
        }
        fflush(stdout);
    }
    return 0;
}

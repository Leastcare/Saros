/*
 * SAROS v0.1 step 3 (R5): guest -> host UDP round-trip probe for QNX 8.0.
 * Sends N numbered datagrams to host:port; the host echo server returns each one unchanged.
 * Reports echoed count, sequence/content matches, and round-trip times on the guest monotonic clock.
 * Usage: udp_probe [host=10.0.2.2] [port=50001] [count=100] [timeout_ms=500]
 * Timing output comes from QEMU TCG software emulation: not a real-time measurement.
 */
#include <arpa/inet.h>
#include <errno.h>
#include <netinet/in.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

#define PROBE_MAGIC 0x50525253u /* "SRRP" little-endian bytes S R R P */

struct probe_pkt {
    uint32_t magic;
    uint32_t seq;
    uint64_t t_send_ns;
    uint8_t pad[16];
} __attribute__((packed));

_Static_assert(sizeof(struct probe_pkt) == 32, "probe_pkt must be 32 bytes");

static uint64_t now_ns(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000000000ull + (uint64_t)ts.tv_nsec;
}

int main(int argc, char **argv)
{
    const char *host = argc > 1 ? argv[1] : "10.0.2.2";
    int port = argc > 2 ? atoi(argv[2]) : 50001;
    long count = argc > 3 ? strtol(argv[3], NULL, 10) : 100;
    long timeout_ms = argc > 4 ? strtol(argv[4], NULL, 10) : 500;
    if (port <= 0 || port > 65535 || count <= 0 || timeout_ms <= 0) {
        fprintf(stderr, "usage: udp_probe [host] [port] [count] [timeout_ms]\n");
        return 2;
    }

    struct sockaddr_in dst;
    memset(&dst, 0, sizeof dst);
    dst.sin_family = AF_INET;
    dst.sin_port = htons((uint16_t)port);
    if (inet_pton(AF_INET, host, &dst.sin_addr) != 1) {
        fprintf(stderr, "bad host address: %s\n", host);
        return 2;
    }

    int s = socket(AF_INET, SOCK_DGRAM, 0);
    if (s < 0) {
        perror("socket");
        return 1;
    }

    long sent = 0, echoed = 0, mismatched = 0, timeouts = 0, send_err = 0, foreign = 0;
    uint64_t rtt_sum = 0, rtt_min = UINT64_MAX, rtt_max = 0;

    for (long i = 0; i < count; i++) {
        struct probe_pkt out;
        memset(&out, 0, sizeof out);
        out.magic = PROBE_MAGIC;
        out.seq = (uint32_t)i;
        for (int k = 0; k < 16; k++) out.pad[k] = (uint8_t)(i * 7 + k);
        out.t_send_ns = now_ns();
        if (sendto(s, &out, sizeof out, 0, (struct sockaddr *)&dst, sizeof dst) != (ssize_t)sizeof out) {
            fprintf(stderr, "sendto seq %ld: %s\n", i, strerror(errno));
            send_err++;
            continue;
        }
        sent++;

        uint64_t deadline = out.t_send_ns + (uint64_t)timeout_ms * 1000000ull;
        int done = 0;
        while (!done) {
            struct probe_pkt in;
            struct sockaddr_in src;
            socklen_t sl = sizeof src;
            ssize_t n = recvfrom(s, &in, sizeof in, MSG_DONTWAIT, (struct sockaddr *)&src, &sl);
            if (n == (ssize_t)sizeof in) {
                if (in.magic == PROBE_MAGIC && in.seq == out.seq && memcmp(&in, &out, sizeof in) == 0) {
                    uint64_t rtt = now_ns() - out.t_send_ns;
                    rtt_sum += rtt;
                    if (rtt < rtt_min) rtt_min = rtt;
                    if (rtt > rtt_max) rtt_max = rtt;
                    echoed++;
                    done = 1;
                } else if (in.magic == PROBE_MAGIC) {
                    mismatched++; /* late echo of an earlier seq, or corrupted content */
                } else {
                    foreign++;
                }
            } else if (n >= 0) {
                foreign++;
            } else if (errno != EWOULDBLOCK && errno != EAGAIN) {
                fprintf(stderr, "recvfrom: %s\n", strerror(errno));
                return 1;
            }
            if (!done && now_ns() > deadline) {
                timeouts++;
                done = 1;
            }
            if (!done) {
                struct timespec ms = {0, 1000000L};
                nanosleep(&ms, NULL);
            }
        }
    }
    close(s);

    printf("udp_probe: target %s:%d count %ld timeout %ld ms\n", host, port, count, timeout_ms);
    printf("udp_probe: sent %ld, echoed_ok %ld, timeouts %ld, mismatched %ld, foreign %ld, send_errors %ld\n", sent,
           echoed, timeouts, mismatched, foreign, send_err);
    if (echoed > 0)
        printf("udp_probe RTT [QEMU TCG emulation, guest CLOCK_MONOTONIC]: min %.3f ms mean %.3f ms max %.3f ms\n",
               rtt_min / 1e6, (double)rtt_sum / echoed / 1e6, rtt_max / 1e6);
    int pass = (echoed * 100 >= count * 99);
    printf("udp_probe: %s (pass rule: >= 99%% echoed with matching sequence and content)\n", pass ? "PASS" : "FAIL");
    return pass ? 0 : 3;
}

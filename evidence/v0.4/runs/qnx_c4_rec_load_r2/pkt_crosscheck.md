# Guest-summary vs simulator cross-check

| Check | guest | expected | result |
|---|---|---|---|
| guest actions_sent == sim applied | 5999 | 5999 | PASS |
| guest hello_sent == sim hello | 1 | 1 | PASS |
| guest shutdown_sent == sim shutdown | 1 | 1 | PASS |
| guest states_rx in [sim states_sent - 1, sim states_sent] | True | True | PASS |
| guest bad_size + bad_magic + foreign_rx == 0 | 0 | 0 | PASS |
| guest send_errors == 0 | 0 | 0 | PASS |
| guest nonfinite_blocked == 0 | 0 | 0 | PASS |
| guest recv_errors == 0 | 0 | 0 | PASS |
| guest wrong_pulse == 0 | 0 | 0 | PASS |
| guest stop reason == duration | duration | duration | PASS |

**Overall: PASS**

Guest timing (QEMU TCG emulation, guest CLOCK_MONOTONIC): period_ms min=2.279 mean=10.0043 max=22.447; overrun_max_us=26098; overruns_ge_1ms=1928; late_ge_period=1924

Note: derived from SRCM packets received by the simulator (not an independent guest log); timing = QEMU TCG emulation, guest CLOCK_MONOTONIC t_cycle_ns

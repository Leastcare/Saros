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

Guest timing (QEMU TCG emulation, guest CLOCK_MONOTONIC): period_ms min=0.456 mean=10.0279 max=183.285; overrun_max_us=200495; overruns_ge_1ms=2643; late_ge_period=2643

Note: derived from SRCM packets received by the simulator (not an independent guest log); timing = QEMU TCG emulation, guest CLOCK_MONOTONIC t_cycle_ns

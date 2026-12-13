# SAROS v0.1 step 4: wire format (SRST 100 B, SRCM 64 B) and tests U1, U2, U3, U7

**Result: all specified tests pass (run3).** 13 Dec 2026, ~13:37 IST. Labels: [T] executed on this machine.
Each run's real output is kept unmodified in its own folder: `run1/`, `run2/`, `run3/` (`00_env.txt`, `01_build_host.log`, `02_ctest.log`, `03_build_qnx_wire.log`, `04_pytest.log`).

## Implementation
| File | Content |
|---|---|
| `qnx/common/saros_wire.h` | Packet sizes, magics `SRST`/`SRCM`, flags, in-memory structs, packed wire structs with `_Static_assert` on size (100 / 64) and every field offset |
| `qnx/common/saros_wire.c` | Explicit little-endian encode/decode (byte-by-byte, layout-independent); decode rejects wrong size (`SAROS_E_SIZE`) and wrong magic (`SAROS_E_MAGIC`) |
| `host/saros/wire.py` | Python mirror: `"<4sQQ18fII"` (100 B), `"<4sQQQIII6f"` (64 B, no padding); `WireError` on wrong size/magic |
| `qnx/tools/wire_dump.c` | Host-only tool driving the C codec for the cross-language test |

Layout (same offsets in C `_Static_assert` and Python `*_OFFSETS`):
- SRST: magic 0, sim_step 4, sim_time_ns 12, q 20, qd 44, target 68, episode_id 92, flags 96 (100 bytes)
- SRCM: magic 0, cycle 4, echo_sim_step 12, t_cycle_ns 20, loop_overrun_us 28, missed_state_total 32, flags 36, cmd 40 (64 bytes)

## Results, run3 [T]
| Test | What | Result |
|---|---|---|
| U7 | C unit tests (`test_wire.c`): sizes, field offsets checked against raw little-endian bytes, round trip, no write past the packet, special floats (NaN, inf, -0, denormal, signaling NaN bit-preserved), every wrong length 0–200, every single-byte magic corruption, swapped magics, NULL args | **2502 checks, 0 failures** |
| QNX portability | `saros_wire.c` compiled with `qcc -Vgcc_ntox86_64 -Wall -Wextra -Werror` | exit 0, ELF x86-64 relocatable |
| U1 | Hypothesis, 200 examples each: value round trip (State, Command); byte round trip for valid-magic packets without a signaling NaN; signaling-NaN behaviour pinned | **PASS** |
| U2 | Hypothesis, 200 examples each: wrong magic, wrong size, swapped magic → `WireError` | **PASS** |
| U3 | C ↔ Python: 1002 SRST + 1002 SRCM cases (seeded random + edge values) encoded by C == Python bytes; Python bytes decoded identically by C; 300 + 300 arbitrary byte packets decoded identically; 24 malformed packets rejected by both with matching codes | **PASS** |
| pytest total | | **19 passed, 0 failed** |

## Findings and test changes between runs (transparent record)
- **run1: 10 passed, 6 failed.**
  - 5 failures: **real finding.** CPython's float32 → float → float32 conversion sets the quiet bit of a *signaling* NaN (e.g. `0x7F81…` → `0x7FC1…`). In every failing case the C bytes were equal to the Python bytes, and C decoded the Python bytes identically. Only a Python decode → re-encode of a signaling NaN differs.
    - Response: the bit-exact re-encode properties now exclude signaling NaNs (counted and printed, e.g. 253 of 1002 SRST cases), and two new tests pin the behaviour (Python changes exactly the quiet bit of that one field). C preservation of a signaling NaN was added to `test_wire.c`. Documented in `wire.py`.
  - 1 failure: test-harness bug (`wire_dump` could not express a 0-byte packet). Fixed in `wire_dump.c`.
- **run2: 16 passed, 2 failed.** The new signaling-NaN tests failed Hypothesis's `filter_too_much` health check before running. Fixed by constructing signaling NaNs directly (no filtering); added `test_snan_strategy_is_signaling`.
- **run3: 19 passed, 0 failed.**

## Not decided here
Whether `saros-ctrl` should reject non-finite (NaN/inf) targets before clamping. That belongs to the clamp/control step (step 5/7) and needs approval.

## Environment
gcc 13.3.0, qcc 12.2.0 gcc_ntox86_64, Python 3.12.3 in `~/saros-venv` with only pytest 9.2.0 and hypothesis 6.173.2 (+ their dependencies, `host/requirements-test.txt`). MuJoCo not installed.

# SAROS recorder verification: fault lab

**Overall: FAIL**

| Check | Result | Details |
|---|---|---|
| R1_file_structure | FAIL | bytes=503896, n_records=2998, header={'magic': b'SRRF', 'version': 1, 'rec_size': 168, 'capacity': 1024, 'rec_prio': 20, 'poll_ms': 20, 'start_ns': 184914911667}, trailer_magic=b'\x00\x7f\xf2\xfa', file_crc_ok=False |
| R2_record_integrity | PASS | records=2998, bad_magic_or_version=0, bad_crc=0 |
| R3_loss_accounting | FAIL | seq_strictly_increasing=True, seq_gaps_in_file=3136566470463541863, dropped_full=2943293697965358883, attempts=3136566470463544861, written=4185682113697652801, pair_errors=0, final_actions=2, bad_records=4109669097719848166, order_errors=12560204641778681525, write_errors=4294967340, notify_ok=0, notify_fail=0, producer_done=0 |
| R4_completeness | PASS | records=2998, sim_applied=5999, drops=2943293697965358883, rec_cycles_not_applied_by_sim=0, sim_cycles_not_recorded=3001 |
| R5_action_pairing | PASS | records=2998, cycle_not_in_sim=0, echo_sim_step_mismatch=0, action_not_bit_exact=0, cycle_meta_mismatch=0 |
| R6_observation_pairing | PASS | echo_not_a_sent_state=0, target_not_bit_exact=0, time_episode_flags_mismatch=0, q_qd_values=35976, q_qd_bit_exact=35427, q_qd_max_ulp=1, q_qd_over_1ulp=0, sim_state_duplicate_conflicts=0 |
| R7_ordering | PASS | cycle_strictly_increasing=True, echo_non_decreasing=True, t_cycle_strictly_increasing=True |
| R8_guest_summaries | FAIL | rec_summary_found=True, ctrl_summary_found=True, rec_integrity=PASS, rec_summary_vs_trailer={'rec_written': (5999, 4185682113697652801), 'rec_dropped_full': (0, 2943293697965358883), 'rec_attempts': (5999, 3136566470463544861), 'rec_seq_gaps': (0, 13145253228627364770), 'notify_ok': (5999, 0), 'notify_fail': (0, 0), 'rec_pair_errors': (0, 0), 'ctrl_final_actions': (5999, 2)}, file_crc32_guest=33b4f0b1, ctrl_summary_vs_trailer={'rec_pushed': (5999, 4185682113697652801), 'rec_dropped_full': (0, 2943293697965358883), 'notify_ok': (5999, 0), 'notify_fail': (0, 0), 'rec_pair_errors': (0, 0), 'actions_sent': (5999, 2)} |

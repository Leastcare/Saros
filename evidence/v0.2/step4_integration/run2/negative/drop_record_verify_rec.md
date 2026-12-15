# SAROS recorder verification: NEGATIVE CONTROL drop_record

**Overall: FAIL**

| Check | Result | Details |
|---|---|---|
| R1_file_structure | PASS | bytes=1007856, n_records=5998, header={'magic': b'SRRF', 'version': 1, 'rec_size': 168, 'capacity': 1024, 'rec_prio': 20, 'poll_ms': 20, 'start_ns': 184914911667}, trailer_magic=b'SRRT', file_crc_ok=True |
| R2_record_integrity | PASS | records=5998, bad_magic_or_version=0, bad_crc=0 |
| R3_loss_accounting | FAIL | seq_strictly_increasing=True, seq_gaps_in_file=1, dropped_full=0, attempts=5999, written=5998, pair_errors=0, final_actions=5999, bad_records=0, order_errors=0, write_errors=0, notify_ok=5999, notify_fail=0, producer_done=1 |
| R4_completeness | FAIL | records=5998, sim_applied=5999, drops=0, rec_cycles_not_applied_by_sim=0, sim_cycles_not_recorded=1 |
| R5_action_pairing | PASS | records=5998, cycle_not_in_sim=0, echo_sim_step_mismatch=0, action_not_bit_exact=0, cycle_meta_mismatch=0 |
| R6_observation_pairing | PASS | echo_not_a_sent_state=0, target_not_bit_exact=0, time_episode_flags_mismatch=0, q_qd_values=71976, q_qd_bit_exact=70875, q_qd_max_ulp=1, q_qd_over_1ulp=0, sim_state_duplicate_conflicts=0 |
| R7_ordering | PASS | cycle_strictly_increasing=True, echo_non_decreasing=True, t_cycle_strictly_increasing=True |
| R8_guest_summaries | FAIL | rec_summary_found=True, ctrl_summary_found=True, rec_integrity=PASS, rec_summary_vs_trailer={'rec_written': (5999, 5998), 'rec_dropped_full': (0, 0), 'rec_attempts': (5999, 5999), 'rec_seq_gaps': (0, 0), 'notify_ok': (5999, 5999), 'notify_fail': (0, 0), 'rec_pair_errors': (0, 0), 'ctrl_final_actions': (5999, 5999)}, file_crc32_guest=33b4f0b1, ctrl_summary_vs_trailer={'rec_pushed': (5999, 5998), 'rec_dropped_full': (0, 0), 'notify_ok': (5999, 5999), 'notify_fail': (0, 0), 'rec_pair_errors': (0, 0), 'actions_sent': (5999, 5999)} |

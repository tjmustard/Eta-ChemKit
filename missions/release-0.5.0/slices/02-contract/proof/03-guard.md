---
slice: OPR.0.5.0.2
candidate_sha: 65afa8d5966cd33f0f5917026a1c97d7aa6047fb
artifact_type: guard
verdict: CLEAR
money_evidence: "iteration 2: 11 new fix tests fail on old code, pass on fix;
  parts 1/2/3 604/998/173 passed, licence gate exit 0"
---

# Guard proof: OPR.0.5.0.2 iteration 2 (Start 8f3a8e10d7d0347b74a839dfab8b7b3d259eaa4b)

Fix round for audit FAIL 1/5 plus the three ruled nits. Runs by hand under the standing lane grant, each under `timeout -s KILL 120 /usr/bin/time -v`, one after the other. No real engine ran; no dependency changed.

## Changes (src/eta_chemkit/runners/contract.py)
1. `_Dir.dispose` checks `group_gone` before `keep`, so the WARNING IO_ERROR naming the group appears with `keep_scratch=True` too (scratch kept either way).
2. `_classify`: row 9 is `outcome.success is not True`.
3. An unreaped leader (`exit_code is None`) is row 8 RUNTIME_ERROR in `_execute` and a failed probe (MISSING_OPTIONAL_BACKEND) in the probe; never exit 0.
4. `_run_group`: `group_gone=False` from before Popen; Popen sits inside the outer try whose finally kills the group and closes the files; a spawn OSError sets `group_gone=True`.

## Tests added (11 new cases, all fail on the iteration-1 code, recorded by running them against `git show 8f3a8e1:.../contract.py`: 7 failed, 5 passed of the 12 selected; the 5 passes are success values that were already rejected)
- `test_a_group_that_will_not_die_keeps_scratch_and_warns[True/False]`
- `test_only_a_real_true_is_a_success_signal` for "false", "true", 1, 0, None, [], {}
- `test_an_unreaped_engine_leader_is_a_runtime_error_never_exit_zero`, `test_an_unreaped_probe_leader_is_never_read_as_exit_zero`
- `test_an_interrupt_right_after_popen_still_kills_the_group`: a `_Job` subclass raises KeyboardInterrupt the instant the engine's `pgid` is set (right after Popen returns, once the grandchild marker exists); asserts the interrupt propagates, the grandchild is dead by pipe EOF and scratch is gone.
- Limit, argued: the one bytecode between `Popen` returning and its assignment to `proc` cannot be hit deterministically from Python. If an interrupt landed there, `group_gone` is still False, so scratch is kept and nothing is removed under a live group; the test covers the adjacent window (first statement after the assignment).

## Green
| run | exit | result | wall | peak RSS |
|---|---|---|---|---|
| new contract tests | 0 | 102 passed | 15.84 s | 61,256 kB |
| part 1 | 0 | 604 passed, 1 skipped | 34.01 s | 75,192 kB |
| part 2 | 0 | 998 passed, 6 skipped | 33.93 s | 169,080 kB |
| part 3 (`tests/test_records.py tests/test_runner_contract.py`) | 0 | 173 passed (71 + 102) | 15.76 s | 58,728 kB |
| licence gate | 0 | every package pass | 0.06 s | 28,336 kB |

Commands are the ones in proof/01-guard.md. Parts 1 and 2 ran slower than in iteration 1 (34 s against 24 s and 30 s) with no code change in them; none passed 50 s. Nothing was killed.

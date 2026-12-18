# Architecture Authority Ruling Record — AI-011 P-2 Re-run on Ollama 0.40.24 (2026-12-18)

**Recorded by:** Claude (A-6), at the Project Owner's instruction. Claude records; it does not rule.
**Source:** the Architecture Authority's review of the P-2 re-run results, relayed by the Project Owner on 2026-12-18. The text below is as relayed.
**Reviewed evidence:** `KYRON_Review\Local_AI_Runtime_Manager_2026-12-18\AI-011_PROBE_RERUN_0.40.24_2026-12-18.md` (SHA-256 `46297f96bd4e5983e3bba0817fc73fbf2d872e976ffca6d45a5eb5a04235f72d`) and `probes_rerun_0.40.24\`.

## 1. Ruling (verbatim, as relayed)

~~~~text
Ruling: IMMATERIAL FOR ARCHITECTURE — IMPLEMENTATION MAY PROCEED.
The measured idle CPU usage of 0.23–0.31 CPU seconds per 60 seconds represents approximately 0.38–0.52% of one logical CPU core. Although the upper measurement slightly exceeds the earlier Q-C6 range, the increase is small, the ranges overlap, and the reported behavior remains intermittent rather than sustained.
This difference does not require an architecture change or specification revision.
Conditions:

1. Preserve P-2 as a historical failure against the original 0.1-second criterion.
2. Preserve the original Q-C6 ruling.
3. Record the 0.40.24 measurements as supplementary evidence.
4. Preserve the approved Rest Mode and keep-loaded behavior.
5. Investigate any substantially higher or sustained idle CPU usage found in subsequent testing.
6. Continue implementation strictly against approved Specification v0.1.5.

No further Authority review is required for this P-2 difference.
Implementation may proceed under the already-granted G2.
~~~~

## 2. How the conditions are kept

| # | Condition | How |
|---|---|---|
| 1 | P-2 stays a historical failure against 0.1 s | Probe reports unchanged; P-2 recorded as FAIL on 0.40.23 and 0.40.24 |
| 2 | Original Q-C6 ruling preserved | Unchanged in Addendum B Rev. 0.6 and the specification |
| 3 | 0.40.24 measurements as supplementary evidence | The re-run report and `probes_rerun_0.40.24\` (0.2344 to 0.3125 s per 60 s) |
| 4 | Rest Mode and keep-loaded behaviour preserved | Implemented as specified (FR-RM-10, FR-RM-13) |
| 5 | Investigate substantially higher or sustained idle CPU in later testing | Carried into the implementation report and manual test M-17 |
| 6 | Strictly against specification v0.1.5 | Implementation under the G2 of 2026-12-18 |

**Effect:** implementation proceeds under the G2 already granted; no specification revision. Commits, merges and pushes remain unauthorized.

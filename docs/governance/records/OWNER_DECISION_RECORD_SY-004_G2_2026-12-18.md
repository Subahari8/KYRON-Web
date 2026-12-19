# Project Owner Decision Record — SY-004 G2 (2026-12-18)

**Recorded by:** Claude (A-6), at the Project Owner's instruction. Claude records; it does not decide.
**Location:** the SY-004 review folder. Placing it in `docs/governance/records/` and committing it need separate authorization.

## 1. Project Owner's decision (verbatim, 2026-12-18)

~~~~text
I GRANT G2 FOR SY-004.
~~~~

**Grant date:** 2026-12-18.

## 2. Basis

| Item | Reference (SHA-256 verified when recorded) |
|---|---|
| G2 request (corrected) | `KYRON_SY-004_G2_REQUEST_2026-12-18_v2.zip`, `6d021931be0e2bfc49959374600130116c20e2f4b69586bc5377c4e2c5ca5f49`. It contains `SY-004_G2_AUTHORIZATION_REQUEST_2026-12-18.md` version 2, `cba5ccf5638083cf78f782a75391a2f6c81e877dc6c368046d401455655ae448` |
| Approved specification | `SY-004_TECHNICAL_SPECIFICATION_v0.1.0_2026-12-18.md`, `bad888ff9c67c145ceeafdec297cc53b8a21c6a10dbfbf4a45f42950e7ef6adb`. Owner approval: `OWNER_APPROVAL_RECORD_SY-004_SPECIFICATION_v0.1.0_2026-12-18.md`. S-1 to S-4: `OWNER_DECISION_RECORD_SY-004_S-1_TO_S-4_2026-12-18.md` |
| Authority ruling | `AA_RULING_RECORD_SY-004_SPECIFICATION_v0.1.0_2026-12-18.md`: APPROVED WITH REQUIRED OWNER CONFIRMATIONS; Q-1 to Q-6 |
| Final readiness assessment | `SY-004_G2_READINESS_ASSESSMENT_2026-12-18.md` version 2, `65ac97efd273fc980a002eb617508ac4112558afecc4ddf2b067891f86310d40`: READY; no blockers; limitations L-1 to L-4 |
| Scope assessment | `SY-004_SCOPE_AND_PROTECTED_PACKAGE_IMPACT_ASSESSMENT_2026-12-18.md` version 2, `8fb7be0178a2e614091b26528fc49cfb04a5a543bd26e5f1671b80ec21c8f92a` |
| Evidence | `SY-004_G2_EVIDENCE_INDEX_2026-12-18.md` version 2, `25d0451c06d3dd0b21d00900f721d2d84df247cb00362212f8c669498ff40c3c`; `MANIFEST_SHA256.txt` as delivered in the v2 package: 78 entries, all verified, file hash `c49d88ebfd13f57668dee55adc80b392636a610cfa27e533db7084a855cf29d1` (the folder manifest is rebuilt after this record) |
| Baseline | Package B Revision 6 (unchanged); G1 `OWNER_DECISION_RECORD_G1_SY-004_2026-12-18.md` |
| Repository at grant | `experimental/m1-m6`, HEAD `6477fca5458282c707a30259320dd2b3eaf8ca01`. No tracked modifications or staged changes; 15 pre-existing untracked files |

*Note:* the Authority's final review of the v2 package is not in the review folder. The grant is the Owner's decision as given.

## 3. Authorized implementation boundary: exactly 14 files

**Source (7):**

1. `eren/execution/history.py`
2. `eren/execution/mission_manager.py`
3. `eren/conversation/continuity.py` (new)
4. `eren/conversation/daily.py`
5. `eren/core/facade.py`
6. `eren/core/contracts.py`
7. `main.py`

**Tests (7):**

8. `tests/eren/execution/test_history_load_status.py` (new)
9. `tests/eren/conversation/test_continuity.py` (new)
10. `tests/eren/core/test_facade_continuity.py` (new)
11. `tests/desktop/system/test_main_briefing.py` (new)
12. `tests/eren/test_sy004_sources.py` (new)
13. `tests/desktop/system/test_tray.py`: SY-003 test change, only `test_t07_only_a_windows_start_asks_for_the_briefing`
14. `tests/eren/core/test_facade_daily.py`: SY-003 test change, only the expected text at line 95

Each file is limited as described in the G2 request §6 and the scope assessment §1.

## 4. Restrictions that stay in force under G2

- **No other file.** Any need for one is a stop condition.
- No desktop UI change (S-4).
- No change to recovery, retention, lifecycle or timestamps.
- No Mission Manager change beyond D-8.
- No thread, timer, polling, network, AI or dependency.
- No SY-003 or AI-011 record change.
- Tests never touch the Owner's real data, registry, Ollama, KYRON process or power state.

**Stop conditions:**

- any difference against the AC-30 recovery evidence;
- any architecture-validator finding;
- any failing existing test other than the two named SY-003 tests.

**Not authorized:**

- commits, merges, pushes, tags or releases;
- acceptance, closure or a Package Index revision;
- moving records into the repository.

## 5. Effect

- **G2 is GRANTED for SY-004** (2026-12-18), within §3 and §4.
- **Implementation has not started.** By the Owner's instruction, it begins only on a separate implementation instruction (planned for 2026-12-19).

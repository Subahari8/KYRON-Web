# Contract Clarification — MP-1 and the One-Instance Check (SY-003), Draft 1

> **DRAFT — NOT IN EFFECT.** Takes effect only with the Project Owner's approval of specification SY-003 v0.1.2. On G2 it is recorded as `docs/packages/RT-004/MP-1_CLARIFICATION_SY-003.md`. No existing contract text is edited.

## 1. Existing contract (unchanged)

| Source | Text |
|---|---|
| **Approved contract:** `docs/packages/RT-001/11_COMPOSITION_CONTRACTS.md` §5 (SHA-256 `49b4fbd7229182346f21e499756d17d3b2cad93af205b1d1b2ad5b6784bc66de`) | `| MP-1 | Creates `QApplication`, ApplicationContext and StartupManager, in that order | ADR-009 | T-036 |` |
| **Repeated in:** `docs/packages/RT-004/04_INTERFACES.md` §1 (SHA-256 `36ee047d6547666d16d2b17f55b0a8a5de14c576160078b418fed436866ccc92`). This file's own status is "DRAFT … Not approved", version 1.0.3 | `| `MP-1` | Creates `QApplication` first, then `ApplicationContext(app)`, then `StartupManager(context)`, in that order. |` |

The Authority named RT-004 MP-1. The same contract is approved in RT-001, so this clarification applies to both places.

## 2. Clarification (exact text)

> **MP-1, clarification for SY-003.** Between creating `QApplication` and creating `ApplicationContext`, `main()` may perform exactly one step: the one-instance check of SY-003 FR-ST-10.
>
> 1. **No other KYRON is running:** `main()` continues exactly as MP-1 to MP-4 require, in the same order.
> 2. **Another KYRON is running:** `main()` asks it to show its window and returns `0`. If the running one does not answer, `main()` tells the user and returns `1`. In both cases neither `ApplicationContext` nor `StartupManager` is created. MP-2 and MP-3 do not apply, and MP-4 has nothing to shut down, because no application was composed.
>
> The check creates no service, loads no configuration, configures no logging and starts no EREN component. It releases what it holds before `main()` returns. No other step may be added between `QApplication` and `ApplicationContext` under this clarification.

## 3. What stays as it is

MP-2, MP-3 and MP-4; ST-1 to ST-5; SM-1 to SM-7; the shutdown order of ADR-009 Addendum B; and M1-WM-8: `WindowManager` creates no tray. `StartupManager` creates it after the window.

## 4. Tests

The existing contract tests (T-036, `M1-T-010`) stay unchanged and must pass. New: T-08 and T-15 of SY-003.

# Retrospective Test Run — M1 to M7 (2026-12-19)

**Authorized by the Project Owner:** "Run the tests" (2026-12-19). **Run by:** Claude (A-6).
**These are new results with today's date.** They show that the as-built code passes its tests today. They do not replace the missing logs of December 11.

| Item | Detail |
|---|---|
| Code | Exact exports of the as-built commits (`git archive`), in temporary copies outside the repository. The loaded code was confirmed to come from the copy |
| Environment | Windows 11, Python 3.12.10, the project's present `.venv`. The installed library versions are today's |
| Isolation | Separate, temporary user-data folders; no visible window. No real Blender or Godot was used |
| Order | The three commits ran at the same time, each in its own copy. Within a commit: the full suite, then each module |
| KYRON's real data folder | Same files, sizes and times before and after |
| Repeated runs | None. Every run passed the first time |

| Run | Passed | Failed | Errors | Skipped | Log SHA-256 |
|---|---|---|---|---|---|
| `FULL_4fdf0a7` | 801 | 0 | 0 | 0 | `82bc1284174ea178863988267245c34b9025fb42a33c8fca01b7f2c3aecd9442` |
| `FULL_b1d0ecb` | 959 | 0 | 0 | 0 | `64362cb55f1bc4e770cc49554d4fdc134f8fc2a9ba877db6cab9060a85f35203` |
| `FULL_0f6bfcc` | 1011 | 0 | 0 | 0 | `a1fc95f591e4a57ff653b4f14436049079d2a18f76f17a88dd698deb38517cfa` |
| `M1_4fdf0a7` | 95 | 0 | 0 | 0 | `3ab401dda90e6fed58e30c193a0e06986ba0477e42aed6183398c474df500083` |
| `M2_4fdf0a7` | 128 | 0 | 0 | 0 | `e0d88eaf549b51715109bc2b251f2f4ecb6c94512567f020682ce2394e69fb30` |
| `M3_4fdf0a7` | 188 | 0 | 0 | 0 | `91ec7ec61884eacc59bab7d530e57dd2e02ddf946176498eeed8abde11268ec1` |
| `M4_4fdf0a7` | 117 | 0 | 0 | 0 | `076c8dc5af6dc2b46c1219f58488d9ff339d9265fb6d022ed1bbc3a9d6e69664` |
| `M5_4fdf0a7` | 67 | 0 | 0 | 0 | `4b116f48ebdb0569dae5cb19447d803ff025ed59404cde34abc32b158c47e08c` |
| `M6_b1d0ecb` | 343 | 0 | 0 | 0 | `1d4f51df051d9ae56a560ea490899b96faae17f0b07149570263b3e2cbc60abc` |
| `M7_0f6bfcc` | 223 | 0 | 0 | 0 | `2e5b97e17f89fbcec46e6a29a00331abd14bbb1be5453bd10842d7f42e91ffe5` |

**Module runs** use the test files in each module's file list. M6 and M7 also changed tests of earlier modules, so those files are included. The module numbers do not add up to the full suite, which also contains tests of RT-001 and the tools.

**Full suites equal the earlier figures:** 801, 959 and 1,011.

**Not covered:** the live behaviour with Blender, Godot and the Windows desktop. That rests on the Owner's hands-on tests.

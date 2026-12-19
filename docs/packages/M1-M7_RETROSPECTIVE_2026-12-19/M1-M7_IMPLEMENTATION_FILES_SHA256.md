# M1 to M7 — Implementation File Lists with SHA-256 (generated)

Generated from Git at `dead99ee1846807b60bbb6cd9ae94f8b327055c9`, read-only. Each SHA-256 is of the committed file at the module's as-built commit.

- **M1 to M5** share one commit, `4fdf0a7`. Files are assigned to a module by that module's provenance record (manifest destinations and "New files"). Empty test-package markers are assigned by folder, and the remaining `tests/eren` files to M3, whose record names `tests/eren/**`.
- **"Also changed before the commit"** names a later module of M1 to M5 that changed the file before `4fdf0a7`. For those files the hash is the M5 state, not the state when the first module was accepted.
- **M6 and M7** list every file their commits added or changed, including files first created by M1 to M5.
- Two files are shared by M1 to M5 and listed once: `docs/provenance/provenance_manifest.json` (`5e5839959834666b6451ca938d11ec78add18e701765fefdc0a312117d197de0`), `tests/tools/test_provenance_check.py` (`fd790ee6a42d9073efedd6f24ee21a860e083210e4a873543f5767158091eb68`).
- **"Changed later by"** names the modules and packages whose commits changed the file after the as-built commit.

## M1 — 26 files at `4fdf0a7` (5 source and assets, 9 tests, 12 documents)

| File | SHA-256 at the as-built commit | Also changed before the commit | Changed later by |
|---|---|---|---|
| `desktop/system/startup_manager.py` | `55ebf17446e16e82f33d99d32759034e8ba13ef9f60d3560557c20e909598541` | M3 | SY-003 |
| `desktop/ui/main_window.py` | `00f89ededb0545b75443ac08abf8ea2c9cfaaf23ce7ac0cc8311c29178931a1b` | M2, M3, M4, M5 | AI-010, SY-003, AI-011 |
| `desktop/ui/theme_manager.py` | `7449c059abe19ac32175e4fdd8514e71f7782f31353d57f38ea15f502e9f8ed9` | M2 | – |
| `desktop/ui/window_manager.py` | `7a34066eba32eb1ec0d2c40cfa5f8ab168868491ea60ce630cf14fa334757519` | M2, M3 | SY-003, AI-011 |
| `docs/packages/RT-004/00_OVERVIEW.md` | `9d71b48c5f12aa49c072b59720630bfade2309dbb63ba8be02fdfd1107fa8147` | – | – |
| `docs/packages/RT-004/01_REQUIREMENTS.md` | `25086ac792e646dcba8af7d9683ffc4d5547c881cfa4b334fd437e62167391df` | – | – |
| `docs/packages/RT-004/02_ARCHITECTURE.md` | `25afd0bfd08ff4427f6229c5a9f2f8a071aea916821e01bae400cc50a8f44a5c` | – | – |
| `docs/packages/RT-004/03_FILE_STRUCTURE.md` | `1fe5e5ee36e152ecd83c0ab608ae6f5160204f6646f1e9066a2dca93708a4846` | – | – |
| `docs/packages/RT-004/04_INTERFACES.md` | `36ee047d6547666d16d2b17f55b0a8a5de14c576160078b418fed436866ccc92` | – | – |
| `docs/packages/RT-004/05_IMPLEMENTATION_PLAN.md` | `61f8fb0f6f18da18817ecf477c3a712e0a2df2db950db34a138e89dfbed7acdc` | – | – |
| `docs/packages/RT-004/06_TEST_PLAN.md` | `f30e469914f7d4ebf9fa415d098a0a5431a3aa2eeb31d3952a9751c0386da36b` | – | – |
| `docs/packages/RT-004/07_ACCEPTANCE_CRITERIA.md` | `b4715a9aa459fc4eb3587d04253c7bcd22fb9b8c5540d92e323713c96ab36cdc` | – | – |
| `docs/packages/RT-004/08_RISKS.md` | `01cbe2a4d53a0f9795475259b9a9529d4621dfc397d591227342a0309f50098b` | – | – |
| `docs/packages/RT-004/09_CHECKLIST.md` | `56588f63586a9d330b402fc6f9ce53d0322d7193375028fc424edf4c97e93a43` | – | – |
| `docs/packages/RT-004/PROVENANCE_PLAN.md` | `d32b1c39b10227c8e2faec3452d2b416ce886eebbbdadf7eefa210ede1bf635c` | – | – |
| `docs/provenance/RT-004.md` | `5dcb443870312028b0ac059e8fe5983b48f1b0faf901dd4186bb065ff9a51497` | – | – |
| `main.py` | `b74b2f6c0fb58d8fb947a7fa5697372c46aaa4a10ebc16b32b94ac6f782b08ca` | – | SY-003, SY-004 |
| `tests/desktop/system/startup_support.py` | `f4c196d36cf0aa05fb3c22e5ecf4360d2d3f6cb336e3766405cbfa478bcdf4b2` | – | – |
| `tests/desktop/system/test_application_bootstrap.py` | `8b368c75f99c4b96c773bd2f1913dbe1015db8e2060ca56cc62e8adbf6d7cd8f` | – | SY-004 |
| `tests/desktop/system/test_startup_evidence.py` | `8a7fa22fbbe789ce813a7e7b870e4cad5e49359affd2fc89765d1bb2c3affe44` | – | – |
| `tests/desktop/system/test_startup_manager.py` | `85a04f8a482f3593e1871bc3d56c1b69a8cd5d6e6f4c17bd1ec6e4c48a03001e` | – | – |
| `tests/desktop/test_boot_foundation_boundaries.py` | `6ab0d87016fc71e1f17e40d56922affa9e1d4b64759e41159e2bb291895f1fb9` | M2, M3, M4, M5 | M6, M7, OBS-001, AI-010, PR-003, AI-011 |
| `tests/desktop/ui/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | – | – |
| `tests/desktop/ui/test_main_window.py` | `da3c15c223693865220a06031a815ce7dc91ff1404601c80e49ed2ca312c0222` | M2, M4 | – |
| `tests/desktop/ui/test_theme_manager.py` | `2e688b8d96da0d47a305cb8152afbcdc4ffb2e335f1a91fc965c9718c3d6db23` | – | – |
| `tests/desktop/ui/test_window_manager.py` | `6d6506ba5b360b18394d963bdde9ca65dd0a87f753bd4c481473c1959ceb31c4` | – | – |

## M2 — 20 files at `4fdf0a7` (10 source and assets, 9 tests, 1 documents)

| File | SHA-256 at the as-built commit | Also changed before the commit | Changed later by |
|---|---|---|---|
| `assets/icons/eren/eren_core_emblem.svg` | `f8213448f9858a0d7b238f2230dbf65878f0c54409c81dce9a417bf86e15076a` | – | – |
| `desktop/ui/ai_core.py` | `fed793eb7323765f80a5ced456f66efdeeb9f4d47a0e54d309292fd024d8bf8b` | M3 | – |
| `desktop/ui/navigation.py` | `fcf78e856e56941d12ccfaf3f3cbaa0e9b73c3402ce379b85dfaa41b9f94db5e` | – | – |
| `desktop/ui/settings_panel.py` | `26378abba991155c8a26a28f0ac464632bddf9e7897a3de372997e3e8a8479b1` | – | – |
| `desktop/ui/stylesheet.py` | `60c285f23ba20bbcd101218a1f3646a8edb97d2ba87109e442ede5d8397178ea` | M3, M4 | – |
| `desktop/ui/theme_tokens.py` | `eb022383d644fa5a5e3b391e5ffe1303c76a75f08ebf469f74626e4ab2cce000` | – | – |
| `desktop/ui/unified_input.py` | `9afd9bd3b933f2505eeafa61791b81d95f9cf639960d4c3a37c16be50bcb186b` | M3 | – |
| `desktop/workspaces/home.py` | `a50120cf034124fab255a861c8060c577e7dfff970a799329037003d22bcfe7a` | M3, M4, M5 | AI-010 |
| `desktop/workspaces/names.py` | `e5029b57e6370853d21022d222a31cc6448bb90bd82dec633edbfcf0f7fa5e93` | – | – |
| `desktop/workspaces/placeholder.py` | `2d8fcfb79bcdeaf8f599e595ddcd3fedd9d26e5f809536db576ace59eb4daf38` | – | – |
| `docs/provenance/M2-DESKTOP-UI-CORE.md` | `2ec4c5a3092e47e9e33eff37dc9a0cee4a00735807f1aae1b318a7ca0e61843f` | – | – |
| `tests/desktop/test_desktop_ui_core_boundaries.py` | `93cf918795e67fc95c29509f8683ed8f791195f4f78dfe6e7ccd1a6a3eff20ce` | M3, M4, M5 | M6, M7, OBS-001, PR-003 |
| `tests/desktop/ui/test_ai_core.py` | `a340015acb01c42ab73f027f79d05e64f946bb683da3dbb7bc0ab990ca7881b8` | – | – |
| `tests/desktop/ui/test_desktop_shell.py` | `1cb70fea57e34e441e50e1d70cd96b279028a217a750f9f936d6aaa7d32c6124` | – | – |
| `tests/desktop/ui/test_navigation.py` | `a74a70c1807cb4994e2314f2ac71c0621cc9efe9a4ed9d8892eba73c699b2f28` | – | – |
| `tests/desktop/ui/test_settings_panel.py` | `b6080ef053c3867b7a70714a403e29071e4bea8fe27eafd0ae7b35824dc18f48` | – | – |
| `tests/desktop/ui/test_theme_application.py` | `551e99bc15344bef0298c2eeca5c096f0548f4c5944e43fde1b6f0da4d34b650` | – | – |
| `tests/desktop/ui/test_unified_input.py` | `63180c4b5280a0707714762f6f1bc765cd5b9380eeedb221551243803875d6e1` | – | – |
| `tests/desktop/workspaces/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | – | – |
| `tests/desktop/workspaces/test_workspaces.py` | `ca771583e9e523ba97d7cc2f9c3cd17da933147b3c2fa00e3a6216590fa02c79` | – | – |

## M3 — 36 files at `4fdf0a7` (22 source and assets, 13 tests, 1 documents)

| File | SHA-256 at the as-built commit | Also changed before the commit | Changed later by |
|---|---|---|---|
| `desktop/ui/eren_bridge.py` | `35f1e7150c07933de35a59f919d3349ddf0edb33447f9b0e72d0e975031e4f98` | M4, M5 | AI-011 |
| `docs/provenance/M3-EREN-CORE-FACADE.md` | `610202df4d0357c8a26886896328943c36796bfaaf02b6ccfd1bd5ba5af5bfad` | – | M7 |
| `eren/brain/brain.py` | `fd577b3d205bbbe74ac2fde4722be2dcca0dd31c88687ddc9bbf2409b88e75e7` | – | OBS-001 |
| `eren/brain/extraction.py` | `a7135b1985a63a9efde4ab4f75cb08a1f543e5d5aa447ae57cc4e10672bd7ad5` | – | – |
| `eren/brain/knowledge.py` | `02e7665e4399c6d86071fa19b995fed1cbef8b45b27dee6e721e3d346690fd97` | – | – |
| `eren/brain/knowledge/brain_commands.json` | `955a775ee0fb8ad0ff409003129694ff505214645068ce336ca604a4b6e73b59` | – | M7, PR-003 |
| `eren/brain/knowledge/colors.json` | `9c80cb4e7008d715254b38ebfc1f9831faf0db2c3a3ba77085e726c0a67ba9f7` | – | – |
| `eren/brain/knowledge/directions.json` | `0dfb106fd290b88e728604e7f0727115ea0b84bf602883cd1426b4117f0d5e7f` | – | – |
| `eren/brain/knowledge/engines.json` | `59f7658cb91d8fa2b4774c43f8446b0d802d99f6c3dd46ab291a5687f37208ba` | – | – |
| `eren/brain/knowledge/file_types.json` | `c84697ad0a4d146d6c7115613b49e77e30df32e909d1bc18bdf46c29f0da91a7` | – | – |
| `eren/brain/knowledge/language.json` | `bccb382a342f4f7ad6898cc639ae890e7ddc12aea8838f0d1ca6d690cb2b0058` | – | – |
| `eren/brain/knowledge/materials.json` | `7580bc87904abefcc7da5e775a27743b78b31e327a2ac37ab063e0770395cbab` | – | – |
| `eren/brain/knowledge/modifiers.json` | `3ccbf106d8173b747733e73cc865a4e0b36e5d2a68cf85220cdff1d0e2c3955e` | – | – |
| `eren/brain/knowledge/numbers.json` | `b5e1585075e53dd7c62721d8c0f5e37e01b3aefe0f2bdf38e5c284db3e266653` | – | – |
| `eren/brain/knowledge/objects.json` | `2b0374eac6d15124b1541cd630b7d05fdcf5dfd8246d7020f09b990eb116ca63` | – | – |
| `eren/brain/knowledge/project_types.json` | `2b819898d25e6c48491d49568ad2dbaffdce40ff2c71510446c6bd0932970667` | – | – |
| `eren/brain/knowledge/units.json` | `d6fad30486dfd93964aa6c7d3e20afbb26a47edb618a777aa347ded4d8a37044` | – | – |
| `eren/brain/text.py` | `3aef851c3917c5078951cd0ce769735d76a27f065bd0fe04d21e965c82fb0733` | – | – |
| `eren/brain/thought.py` | `216607063720432b5c44daf2713fcfe5e7f065ea33024f277e5c60ace1426350` | – | OBS-001 |
| `eren/brain/validation.py` | `529db048492d48eaa2d6c3010fb5beb855d53cc4e33a5265af79a92d73ca75a9` | – | M7, OBS-001 |
| `eren/conversation/handler.py` | `cd610e6a2c10a23ae215c5cba5d92f06903604ccd6ee2a82e3f3faa61c452bf6` | – | M6 |
| `eren/core/contracts.py` | `eb16b9a730446be013f78192b7d2a015501cac2fc2b8a0a84ca9ea6f1b7260f6` | M4, M5 | AI-010, MM-004, EX-004, SY-003, SY-004 |
| `eren/core/facade.py` | `c5f11359b55818e23a47926e33e6a2176b8cbd98ff368c5f7e2b8dfac544fc5f` | M4, M5 | M6, M7, OBS-001, AI-010, MM-004, PR-003, EX-004, SY-003, AI-011, SY-004 |
| `tests/desktop/system/test_eren_composition.py` | `836c3c7a80e8eaf206c92ed7efb4bcb3b8727fa78d7e12a35ee08208680b0e6f` | – | – |
| `tests/desktop/ui/test_eren_integration.py` | `0fdcf5e971f9b7bbba677e005af734a883746b01e821ef6d9ac7ec7a128f851e` | – | – |
| `tests/eren/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | – | – |
| `tests/eren/brain/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | – | – |
| `tests/eren/brain/source_brain_golden.json` | `1528b5aa78459865f311200f1c0d34cbdba2fe8475568a1106cd9ab7bfb7d504` | – | – |
| `tests/eren/brain/test_brain_characterization.py` | `46ac2116842e095c75ad788272d395a7072fd7a945499a29ec8dc100d2e4f647` | – | – |
| `tests/eren/brain/test_brain_units.py` | `00f26eb74821f676aa19c06dc3fd2ac877f9791a6005d0cc300efa513cd1aa42` | – | M7, PR-003 |
| `tests/eren/conversation/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | – | – |
| `tests/eren/conversation/test_handler.py` | `27f362b9cd6f6937c9f61c259b1a303241657e2ce7bf486ed9846f5b711ead65` | – | – |
| `tests/eren/core/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | – | – |
| `tests/eren/core/test_contracts.py` | `377959a10cfb731ade8117caef432987d7995c7b629ab8ea98a951ac293647b0` | – | – |
| `tests/eren/core/test_facade.py` | `8407a2a511237bc18b6423f6d625d55d46ab6810044ff1ad81e6a1ad1a24c11f` | – | – |
| `tests/eren/test_eren_boundaries.py` | `541dc095d5bd48095fc713a3f4676c79f6853ccfd7c5c47ba152a278179cd1e2` | M4, M5 | M6, M7, OBS-001, AI-010, PR-003, EX-004, AI-011 |

## M4 — 20 files at `4fdf0a7` (6 source and assets, 13 tests, 1 documents)

| File | SHA-256 at the as-built commit | Also changed before the commit | Changed later by |
|---|---|---|---|
| `desktop/mission_manager/mission_view.py` | `60d7af5da08d0e433049e443ededac6c13aec79cac35b399c272210ce7f43112` | – | – |
| `docs/provenance/M4-MISSION-MANAGER.md` | `1f9234915200a3bb2ae9d0e8a48562e7b8631334bf300f6316dc3503eb3a8d88` | – | – |
| `eren/execution/history.py` | `587b648698e6c50edd40dd0187faf718fbabfa663ddb69c08be2ebefdc59738b` | – | M6, SY-004 |
| `eren/execution/mission_manager.py` | `48befce1a7414b8a8815c6ad89c103acb53162bfded7b109f41f7d475e13a6f3` | – | M6, SY-004 |
| `eren/execution/models.py` | `420c1ad7ad6248a135972c784e52125a6bad9da63906575f7429097d2414634c` | – | M6 |
| `eren/execution/registry.py` | `3cd21e95f34cd7cb24222d29d18eea0630bd5756134067d99f03c6db258c48af` | – | M6 |
| `eren/planning/plan.py` | `1dde007f4029bee58af29580557eb896f530d48603daf281e941b74061df14f3` | – | OBS-001, PR-003 |
| `tests/conftest.py` | `ece4930ae38f32f68acdf1f4566cde4912d2c730393abfc1fed5e9d59e291fcd` | – | AI-010, EX-004, SY-003, AI-011 |
| `tests/desktop/mission_manager/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | – | – |
| `tests/desktop/mission_manager/test_mission_view.py` | `853b30505f4d2299e51d883adb9f1c78417bc5d84bac6214dda23f8696285b19` | – | – |
| `tests/desktop/system/test_mission_composition.py` | `4037442e81e4adfd84e16049a18b979c7c96f4c5cef000d8c9e19b262c82a8b8` | – | – |
| `tests/desktop/test_mission_boundaries.py` | `b5ad6bed11c30350ee9cc60a710abfbb8bc06c912108b6f2214150cf817f988b` | – | – |
| `tests/desktop/ui/test_mission_integration.py` | `e6d30f6fb57dd26502e936a1a2cd95b97f49c1730c1ecfe21b3437683de0ac08` | – | M6 |
| `tests/eren/core/test_facade_missions.py` | `cd70f84b8f066e8cf131124c9be04c252728978bf2782cbb078e68a65ee838b5` | – | M6 |
| `tests/eren/execution/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | – | – |
| `tests/eren/execution/support.py` | `f5cf90cec3fe18317da4a68e3a590dfb92c2f92b349a519654beafe1e9f398dd` | – | M6 |
| `tests/eren/execution/test_mission_manager.py` | `d13d3d66f7933096c57a69013af5ddf93b5a3920e0bf4af87a90fa57626b97f3` | – | M6 |
| `tests/eren/execution/test_models_registry_history.py` | `071eb701252ef76161f72606ec3b7e3311f6c7d4cda855e937dfa72f54824f6f` | – | – |
| `tests/eren/planning/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | – | – |
| `tests/eren/planning/test_plan.py` | `ca065e6be5e324f7c737c08a37bcb6dc6a0987184dd20f60736b1387c2d1d8fc` | – | PR-003 |

## M5 — 17 files at `4fdf0a7` (6 source and assets, 10 tests, 1 documents)

| File | SHA-256 at the as-built commit | Also changed before the commit | Changed later by |
|---|---|---|---|
| `desktop/ui/file_search.py` | `b2a1f4d7054b6bc0bb41dec1062d6dea0d80ade7726fb5d35f9d21fef442688e` | – | – |
| `docs/provenance/M5-FILE-DISCOVERY.md` | `f8ac6e0623a04c53a4e1accf59e32a92e4164ca14a0124dd9f9c33393b8041b5` | – | – |
| `eren/files/folders.py` | `9f714393b1fe00cca88174998c1857ad6e91d979b7a51044a1f60648847c5845` | – | – |
| `eren/files/scanner.py` | `e8933806d10279d9208b09c984652e06bf9be01f87539e300041415d9544b469` | – | – |
| `eren/files/service.py` | `88e99d01d4a6d4dbb3b56ba958192d18dbfaa2d11a64409e2f81eeb17d5880a8` | – | – |
| `shared/contracts/files.py` | `70b63e9b7260f26a81f21a1bcafe5a350ca4ecade55873e572d7dbe642544c9b` | – | – |
| `shared/storage/file_index.py` | `b890cb8e45847cef9fef736cb14ea132fbe6d7abaa4d3f4629ac1e58dd43a262` | – | – |
| `tests/desktop/ui/test_file_search.py` | `1f68fb74f05760009d82fc05be3790501a0b90bce929ea661e0dba8cbf12d642` | – | – |
| `tests/desktop/ui/test_file_search_integration.py` | `7530c8067acdf63d07280bbd2e29e7740f16fb6d97097cd22ad996b251d88ff7` | – | – |
| `tests/eren/core/test_facade_files.py` | `9e2045c1a732debe318e6081b9396f142e79b29fd77f0287877effd000d90e67` | – | – |
| `tests/eren/files/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | – | – |
| `tests/eren/files/support.py` | `32da0768b76882dc5f85a01848201af1cb3a907b580dd44ec244b81a78fa00a3` | – | – |
| `tests/eren/files/test_scanner_and_folders.py` | `e8c4f7a72ebe6569c3a4ab6eb6a7ecdc448103f07d8bdd74858a60aa4e6c1bdb` | – | – |
| `tests/eren/files/test_service.py` | `d00626e242afd5394bcaa38f29eeb8f3666d778300eb125f32b769917a248077` | – | – |
| `tests/shared/storage/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | – | – |
| `tests/shared/storage/test_file_index.py` | `4c61bf10e1448e187e51ff208e7f3f444a12521a98f93ca7662c4f0e521fb4e5` | – | – |
| `tests/test_m5_boundaries.py` | `89c9d61db076b2ed0116190588d57fa4e811877e12fef8fa55aebedef53f45ee` | – | – |

## M6 — 36 files at `b1d0ecb` (16 source and assets, 18 tests, 2 documents; 21 added, 15 changed)

| File | SHA-256 at the as-built commit | Also changed before the commit | Changed later by |
|---|---|---|---|
| `docs/provenance/M6-BLENDER-INTEGRATION.md` (added) | `8bbece08ff71857618b08bad669f8dbb2d4347000f13c0b3c22a822c8ab08554` | – | – |
| `docs/provenance/provenance_manifest.json` (changed) | `5b7a56281e166158ae5596c56d6e90601c85a5502755f12439191e3c15fd040d` | – | M7, OBS-001, AI-010, MM-004, PR-003, EX-004, SY-003 |
| `eren/conversation/handler.py` (changed) | `2e7fc8c01170ef5876dac0bec16dc5bd022867d76224793c8b9762eee160bb79` | – | – |
| `eren/core/facade.py` (changed) | `cfd6034ba2bae447ad7b067a53f70844b2784d4c803e4abc66de1da529efe4f5` | – | M7, OBS-001, AI-010, MM-004, PR-003, EX-004, SY-003, AI-011, SY-004 |
| `eren/engines/blender.py` (added) | `279adbdb21691b262da00f4054724495ee85458f41f0eaada5326f31d5220fba` | – | – |
| `eren/execution/history.py` (changed) | `79f818e885642a36b205ef311f203d484da9458640b5e39220b1ea068196d8fd` | – | SY-004 |
| `eren/execution/mission_manager.py` (changed) | `ae0cdf7c60d4fd6a331c89b4ef4ba562592fc04d0a587d7b2e56b8fad17e781d` | – | SY-004 |
| `eren/execution/models.py` (changed) | `031c712f9c70cdda789f749deb0d41e3f29bd36a1ae31f69dd8d2233bca1dde9` | – | – |
| `eren/execution/registry.py` (changed) | `2118a01e9a970c7afc7868985e6da837d83c2fb9432fabd82c74b02859ce5244` | – | – |
| `integrations/blender/addon/__init__.py` (added) | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | – | – |
| `integrations/blender/addon/kyron_bridge/__init__.py` (added) | `fbc3e86687c0dce5d954b3c6e1c8e02b74d01b9624ee2792948496157b8084de` | – | – |
| `integrations/blender/addon/kyron_bridge/adapter.py` (added) | `b989f9c963111c501637a976c5876e3f00680d4443902394981e54658acd9463` | – | – |
| `integrations/blender/addon/kyron_bridge/bridge_server.py` (added) | `a3e74c76defca75369889795ca9b5b632c6d09682d839ef9a600dcd755babde6` | – | – |
| `integrations/blender/addon/kyron_bridge/contract.py` (added) | `bf90f47d65ce78a4d82db89f0f0758a619db1930f04eb6224ea9e6673efcc04f` | – | – |
| `integrations/blender/addon/kyron_bridge/executors/__init__.py` (added) | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | – | – |
| `integrations/blender/addon/kyron_bridge/executors/create.py` (added) | `dce9996478b373b6c2fb3914216ecd2301aec96dedf84a21a0aefa87c4d8334a` | – | – |
| `integrations/blender/queue_client.py` (added) | `651809d03871662e2c765089d980c732d1838c61d11704728063f8d7ef6320a5` | – | – |
| `shared/contracts/blender.py` (added) | `e7d0179f686fb9d8c0ca26516c425d61b72a452df5bfd03b332873f5d16f5720` | – | – |
| `tests/desktop/test_boot_foundation_boundaries.py` (changed) | `27b2b1b2a86fc541ba1b98458c160568eb1fea5b6d9c901dd288f9b98b37dbbf` | – | M7, OBS-001, AI-010, PR-003, AI-011 |
| `tests/desktop/test_desktop_ui_core_boundaries.py` (changed) | `baed50eb0cb2fc044218619e3bddfc3233a5ac4b72e71553449b2af035add9da` | – | M7, OBS-001, PR-003 |
| `tests/desktop/ui/test_mission_integration.py` (changed) | `a0afcfa85c2781726fedfd1c157fb9104df1976892487181a3b9125aa9dcac0d` | – | – |
| `tests/eren/core/test_facade_missions.py` (changed) | `9fe78656292cd7668585062b02fefd48ced368893b0e813f738f78d8528f5579` | – | – |
| `tests/eren/engines/__init__.py` (added) | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | – | – |
| `tests/eren/engines/test_blender_executor.py` (added) | `86002106d863a042db31218c0be3bedc3aceb7209daefc21da47f379c04d2044` | – | – |
| `tests/eren/execution/support.py` (changed) | `e08f14b36ba4751f7c9da48da095378f80a76ee67407d15a1ab02bee679b2ae7` | – | – |
| `tests/eren/execution/test_mission_manager.py` (changed) | `e123a6cf6c24c5b2b785f3bb3ba125360d1d28fd7eef9f52e8be0a562c983de7` | – | – |
| `tests/eren/execution/test_r9_alignment.py` (added) | `bb3f3f747cad3d75af1b58e3e9eda3624881636f3c683363f85728d3da1b7596` | – | – |
| `tests/eren/test_eren_boundaries.py` (changed) | `e53408d30b83f98e38de5af3a68d7feeff8da51cb8cce7bded6e2816ba041024` | – | M7, OBS-001, AI-010, PR-003, EX-004, AI-011 |
| `tests/eren/test_m6_fixes.py` (added) | `1beaa02e88a722b34a712bbe37c3bdcadf973270de85fb7ee22ede45a0dde53c` | – | – |
| `tests/integrations/__init__.py` (added) | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | – | – |
| `tests/integrations/fake_blender.py` (added) | `951d4a8860a362b8e9325688dd21cea3405aace7b9de004d01c2223a0a0c15f9` | – | – |
| `tests/integrations/test_blender_addon.py` (added) | `86819669b9a07fde44c6152cca31a914e14ae5b5d4991dc25b945ecb1c7bb9be` | – | – |
| `tests/integrations/test_blender_owner_markers.py` (added) | `6c396f14fcc57b620be13baf2c603ecd094548e0ed7ba5ca8dfd9a08852167ea` | – | – |
| `tests/integrations/test_blender_queue_client.py` (added) | `04289355a5c7eecd1438eba489a01f640f51ac11b7f9a352e9a5bece2961344f` | – | – |
| `tests/shared/test_blender_contract.py` (added) | `8ca7aa522bc152220a38107c828e1af291300b266f0fff7a654ee56a85d56944` | – | – |
| `tests/tools/test_provenance_check.py` (changed) | `9fb7988fec73b22f9ba1ff0c92ebe33597ff187c72eb498335530e8a6dadb11b` | – | M7, OBS-001, AI-010, MM-004, PR-003, EX-004, SY-003 |

## M7 — 15 files at `0f6bfcc` (5 source and assets, 7 tests, 3 documents; 5 added, 10 changed)

| File | SHA-256 at the as-built commit | Also changed before the commit | Changed later by |
|---|---|---|---|
| `docs/provenance/M3-EREN-CORE-FACADE.md` (changed) | `f4e2852db3334156e0545bef598f872d7250d66a5078a2cf2c0da6e48fc192d8` | – | – |
| `docs/provenance/M7-GODOT-INTEGRATION.md` (added) | `6a8eac6210ef58ee378d06f5695e17adb5dd278e6f3b0dda25afa85ad39b2440` | – | – |
| `docs/provenance/provenance_manifest.json` (changed) | `45eaa6211eb29b8fca72af8014f6e81e96faa3e07d6fa01aaf0edcc10270b2cf` | – | OBS-001, AI-010, MM-004, PR-003, EX-004, SY-003 |
| `eren/brain/knowledge/brain_commands.json` (changed) | `0bae2ab1e6e340f118b018fae80e7a579b98b670b92b1b1c9d064b91a86d25de` | – | PR-003 |
| `eren/brain/validation.py` (changed) | `f4fbfb82e5404e2e7941db6139b2056e1515dc9b75e5cd5d35ba9de701cdcb71` | – | OBS-001 |
| `eren/core/facade.py` (changed) | `9ea28196f4eec5af599403c25761e6828d3444d8c8adac1b55b74c47bef24891` | – | OBS-001, AI-010, MM-004, PR-003, EX-004, SY-003, AI-011, SY-004 |
| `eren/engines/godot.py` (added) | `62b5f708e61dbb972e5290b028c6fc6bed9b1942dfe1911190b789b5a9731603` | – | – |
| `integrations/godot/launcher.py` (added) | `837197247b279d20b7aebd29805d5885f242be6b9665efcd059c08ef1aff07a3` | – | – |
| `tests/desktop/test_boot_foundation_boundaries.py` (changed) | `b40b5280a9fbc591a7ff51655e0cc29307dbeccebc8ea66ca228debc860453d2` | – | OBS-001, AI-010, PR-003, AI-011 |
| `tests/desktop/test_desktop_ui_core_boundaries.py` (changed) | `6fb7afd95c7961e6b475e031bc019c17c4aad00695442ccc57fdafbd9b1f2b26` | – | OBS-001, PR-003 |
| `tests/eren/brain/test_brain_units.py` (changed) | `81c709d627f7e261246de3636164008b4fae24d88a4c281a2dc1944d8f8a9fc9` | – | PR-003 |
| `tests/eren/engines/test_godot_executor.py` (added) | `09cd653896ffdadc3c11b256a6a409b430231457e59714cbcef87f19d35b58e3` | – | – |
| `tests/eren/test_eren_boundaries.py` (changed) | `335c0681c117acd9124e8e9543797cb07e5cb90877ac0687a2cf374e93661b7b` | – | OBS-001, AI-010, PR-003, EX-004, AI-011 |
| `tests/integrations/test_godot_launcher.py` (added) | `219993bc3e2e65779e72bf325de7131f5bc953295e1113e22acb2d04313e2c3c` | – | – |
| `tests/tools/test_provenance_check.py` (changed) | `0ca51bfc12d97922ca218e01acef5f6507bb526c91b7a2c02f302c81db92a29c` | – | OBS-001, AI-010, MM-004, PR-003, EX-004, SY-003 |

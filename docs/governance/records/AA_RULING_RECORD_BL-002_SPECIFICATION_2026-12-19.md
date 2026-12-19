# Architecture Authority Ruling Record — BL-002 Specification v0.1.0 (2026-12-19)

**Recorded by:** Claude (A-6). Not placed in the repository.
**Reviewed:** `BL-002_SPECIFICATION_v0.1.0.md`, SHA-256 `1cef34fd26b9f196ff6b888fa9fbd1a000c91bb23535ba7defcc6b6064cfef3c`.
**Ruling:** **APPROVED WITH REQUIRED CORRECTION** (FR-4). Applied in `BL-002_SPECIFICATION_v0.1.1.md`.
**Form of the relay:** by the Project Owner, 2026-12-19. The Authority's own full text was not supplied. The text below is the Project Owner's message, word for word.

~~~~text
We have received the Architecture Authority's ruling on BL-002.
Ruling: APPROVED WITH REQUIRED CORRECTION.
Your task is to apply the correction, produce a revised specification and stop for Project Owner approval.
1. Required correction
In `BL-002_SPECIFICATION_v0.1.0.md`, FR-4 currently describes a test that inspects every Python file in the Blender add-on and rejects every function without complete annotations.
This is too broad.
Revise FR-4 so that:

* The test checks only the ten explicitly identified functions in BL-002.
* It verifies the required parameter and return annotations for those ten functions.
* It does not impose new annotation requirements on unrelated functions.
* It does not expand the approved implementation scope.
* The test continues to enforce the existing restriction that the Blender add-on must not import KYRON modules.

2. Preserve all other approved requirements
Do not change:

* The ten function targets.
* The five-file implementation scope.
* The approved use of `typing`.
* The approved use of `Any` for Blender API objects.
* The queue-based Blender architecture.
* Existing runtime behavior.
* Existing error handling or execution flow.
* Any unrelated tests or source files.

No additional dependencies are permitted.
3. Version and evidence

1. Create specification revision v0.1.1.
2. Preserve v0.1.0 unchanged.
3. Record the exact FR-4 change.
4. Generate the SHA-256 hash of the complete revised specification.
5. Compare v0.1.1 against v0.1.0 and report every changed line.
6. Verify that no unrelated requirement changed.
7. Update the review manifest.

4. Verification
Perform read-only checks to confirm:

* All ten function targets remain correct.
* The proposed test is limited to those ten functions.
* No implementation has started.
* No source code or existing tests have been modified.
* No package scope has expanded.

5. Governance restrictions

* Do not implement BL-002.
* Do not modify production source code.
* Do not modify existing tests.
* Do not assign another package ID.
* Do not grant G2.
* Do not commit, merge, push or tag.
* Do not modify the Architecture Authority's ruling.
* Do not introduce additional governance requirements.

The Project Owner has already granted G1 and approved register rows R-18 to R-24. Preserve those decisions.
6. Final response
Report only:

1. Revised specification path and version.
2. New SHA-256.
3. Exact FR-4 correction.
4. Line-by-line change summary.
5. Verification results.
6. Confirmation that implementation has not started.

STOP after preparing v0.1.1.
The revised specification must be presented to the Project Owner for explicit approval. G2 remains ungranted until the Project Owner separately approves the exact specification and grants G2.
~~~~

This ruling is not the Project Owner's approval of the specification, and it grants no G2.

# Historical QA inspection evidence

A completed paid material workflow's historical QA finding may refer to its then-canonical `reports/material_validation.json`. A subsequent material inspection legitimately replaces that path. Historical review validation (`require_current=False`) now resolves this one supported evidence type to the same review owner's successful `inspect_materials` workflow snapshot.

The resolver checks the exact review owner path and declared finding reference; typed request, plan, completed state and reservation binding; the original paid epoch/source and scene; the succeeded operation result and exact terminal state; the declared workflow-snapshot output; the successful attempt and input/output fingerprints; completed step artifacts; and the exact snapshot hash and inspection schema/job/runtime/success fields. Ambiguous, missing, failed, cross-workflow or changed evidence fails closed. No global SHA lookup or current-output acceptance is introduced.

`require_current=True` still verifies current canonical evidence without fallback. Other historical evidence types retain their existing strict behavior. Retaining a historical inspection does not mark its warnings fixed, accept a current asset, grant a retry or create source authority.

Regression coverage uses a byte-copied real job, including parent13 evidence after material14 canonical replacement, missing/tampered owner proof, and an explicitly simulated later material15 canonical replacement. The latter is not a claim that material15 was executed. Read-only original-review verification is separately logged. Source-companion migration is separate.

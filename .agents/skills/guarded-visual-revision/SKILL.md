---
name: guarded-visual-revision
description: Convert V0.6 QA findings into hash-bound, user-approved, single-use SceneSpec revisions and verify convergence.
---

# Guarded visual revision

## Newly bound authoring policy

For `improvement_first_v1`, the host may issue a distinct single-use authoring decision
inside the existing finite mandate. Never create CandidateReviewApproval or
WorkflowApproval on the user's behalf. Use the native isolated candidate, source
rehash, CAS/rebuild/rollback path; inspect paired renders before adoption. Mesh
failures and regressions reject a candidate while remaining corrections stay bounded.
The legacy approval and scalar restrictions below remain unchanged for old jobs.
See docs/authoring_policy.md; delivery and human acceptance are separate decisions.

1. Start from a persisted VisualQAReport and exact SceneSpec/camera hashes.
2. Suggestions from a generated target alone are always manual review items.
3. Restrict executable candidates to whitelisted SceneSpec paths and mark them `approval_required`; external custom-mesh payload changes require manual work.
4. Lock the comparison camera and every unrelated object/material ID.
5. Compile only explicitly selected candidates into the existing RevisionPlan contract.
6. Require an explicit, hash-bound, single-use user approval before application.
7. Archive the prior SceneSpec, apply once, rebuild, rerender with the same camera, and reevaluate constraints.
8. Accept the revision only if direct-reference score improves and measured constraints do not regress; otherwise report rollback required.

An explicit `VisualFindingSetV01` may identify structural errors that this scalar guarded path cannot fix. Route those to V0.4 structural candidate authoring and its exact Standard approval, with a fixed hypothesis and before/after render comparison. Do not relax this legacy path's direct-score gate or convert Codex findings into user approval. New structural evidence may improve observed volume even when the legacy outline score falls; report the separate companion result and seek the applicable exact candidate approval. Preserve old QA, approvals and SceneSpec history.

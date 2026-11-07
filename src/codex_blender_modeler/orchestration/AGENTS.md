# Orchestration subsystem instructions

Before editing this directory, read:

- [Approvals and authorization](../../../docs/agent/approvals_and_authorization.md)
- [Evidence hashing and history](../../../docs/agent/evidence_hashing_and_history.md)
- [Autonomy and controller safety](../../../docs/agent/autonomy_safety.md)
- [Detailed workflows](../../../docs/agent/workflow_reference.md)

Normative focus: CBM-INV-045..066 and CBM-INV-072..112.

Requests, routes, plans, candidates, markers, attempts, snapshots, and receipts are immutable exact evidence. Distinguish expected derived supersession, artifact conflict, scope/safety blocking, host failure, quality outcome, and approval wait. Existing workflow history is never retroactively repaired or reclassified.

New request-bound authoring follows [authoring policy](../../../docs/authoring_policy.md).
Host policy records are not WorkflowApproval. Routine gates may advance through QA;
delivery preparation still requires a separate user decision. Preserve the legacy parser,
native atomic promotion, rollback and all pre-existing evidence.


# Exact partial-plan recovery

The existing public `workflow-reconcile` CLI and `reconcile_short_workflow` MCP
entry points share the same locked host recovery path. They execute no native tool.
An explicit, published prebinding source successor may admit only its exact existing
partial workflow request, plan, routing and staged intent bytes. Admission calls the
ordinary `bind_workflow` path, which prices and reserves the complete workflow using
the current finite budget before publishing its binding and reconstructing state.

There is no new workflow, reset, refund, human approval or extra allowance. A source
companion does not itself reserve material/native work. An unmatched explicit
authoring partial plan fails closed in both reconcile and resume; it cannot fall
through as an unpriced legacy run. Existing stateful unbound legacy workflows without
explicit authoring companions retain their historical meaning.

If interrupted before reservation, the same exact companion must pass again. If
interrupted after reservation but before binding, the existing paid-orphan validator
recovers that reservation without charging it again. If binding exists, the ordinary
exact binding check applies. Native execution remains separate from reconciliation.
Immutable request, plan, routing, correction, source companions and paid prefixes are
never rewritten by recovery. A changed plan, source, scope, intent, conflicting
reservation or unexpected native attempt remains a boundary failure.

`tests/test_authoring_operation_recovery.py` covers public fail-closed behavior,
real reservation and binding publication failpoints, uncertain publication outcomes,
repeated reconciliation and native-zero behavior. Its admission-seam fixture tests
do not replace complete source-successor validation or real-job copy evidence.

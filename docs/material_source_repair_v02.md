# Exact pre-swatch material source repair (0.2.0)

This additive companion retains the `material_host_checkpoint_source_repair` kind and
create-once per-epoch path. Version 0.1.0 still requires completed swatches/report and
the `material_swatches` approval gate. Loading never migrates older evidence.

Version 0.2.0 permits only an explicitly `blocked` `material.swatches` step with
`host_failure` and the exact historical-material-validation stale-evidence error,
zero attempts, no output digest and no completion/start timestamp. Nine exact prior
steps, including successful build and inspect, must be complete. Remaining steps have
not run. The archived blocked state remains blocked evidence after continuation.

The current blend, scene inventory, material inspection and material plan must match
unique immutable snapshots from the same paid workflow's succeeded declared host
steps. The retained scene/model, request, plan, reservation, complete paid ledger prefix,
source-before/source-after validation and all attempted output hashes remain exact.
Live admission rejects any extra attempt, settled result or changed source. Historical
validation reads preserved checkpoint archives, never rewrites or reclassifies them.

This grants no new budget, native calls, retries, human approval or visual acceptance.
It only binds tested runtime repair to remaining previously funded work. Append uses
the existing reservation lock and create-once publication. Generic failures, actual
swatch attempts, permission denial, cancellation, native errors or changed geometry
cannot use this checkpoint.

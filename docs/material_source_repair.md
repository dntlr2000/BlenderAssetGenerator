# Exact material-host source repair

`MaterialSourceRepairV01` is an append-only companion for an already-paid material workflow paused at `material.approval` after its ten host steps succeeded. It records neither human acceptance nor new budget, retry, native execution, delivery, or geometry authority.

Admission requires exact proposal/activation, tested old/new runtime hashes, the complete decision prefix, the unpaid-result checkpoint for the current material reservation, immutable request/plan/binding/state, and every successful host attempt with declared output paths and fingerprints. Original workflow and ledger files are never edited. The host archives checkpoint bytes, publishes one companion under the reservation lock, and rejects conflicting companions.

Historical validation reads archived checkpoint state while preserving existing immutable workflow output snapshots. Source resolution validates prior companions first. Decisions through the checkpoint keep their old source; later decisions use the tested new source. Epoch-history collection includes the entire archived closure and checks the transition when a successor uses it.

This is distinct from material-output succession: that validator must independently prove that each changed canonical output matches the paid successful host attempt and typed promotion/inspection evidence. Neither mechanism skips file hashes or counts a warning as fixed. Normal QA and approval gates still apply.

Tests include actual independent-copy admission, append and fresh-context verification without a source mock or native execution. Synthetic semantic tamper tests are identified as fixtures; they are not production approvals.

After the workflow completes, the collector resolves this typed companion's exact declared historical references to its SHA-addressed checkpoint blobs. The live completed state is collected separately; neither state is rewritten. Missing, modified, or undeclared snapshot aliases fail closed.

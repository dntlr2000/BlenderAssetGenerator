# Promotion source succession

Normal V05 promotion aliases require the exact paid source, not necessarily the immutable proposal source: an already-validated zero-consumption source repair can bind that proposal to a later execution source. `promotion_execution_source` reads only `initial_effective_source`, whose existing validator checks the exact proposal, activation, historical prefix, source-validation evidence and hashes. It does not dispatch postpromotion amendments or grant new authority. Same-root/same-epoch recursive entry fails closed and its context is always reset.

Normal alias runtime, paid promotion source, and native-proof source_before must all equal this validated pre-promotion source. All original workflow, receipt, successful attempt, snapshot, current scene/model pair and ledger checks remain required. A missing or invalid repair never authorizes a differing runtime.

A subsequent completed-promotion source amendment uses the existing SuccessPromotionSourceAmendmentV01 append-only API. Its source_before equals the verified execution source and source_after names the newly tested source. The original proposal, activation, repair, reservations, outcomes and receipts remain unchanged. No native allowance, role allowance, replay or human acceptance is created. Full effective_source must not be called from this prior-source resolver.

Live admission must be separately verified against an independent byte copy with the real source digest. Synthetic dispatch tests and historical-runtime unit fixtures are not live authority proof.

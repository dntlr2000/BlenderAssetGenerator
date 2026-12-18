# Historical QA strategy correction source succession

Creating or appending a `QAReviewStrategyCorrectionV01` remains exact to the current
executable source digest. No correction file, finding, hypothesis, paid decision,
result, material channel or historical completion is rewritten.

Only `effective_strategy` may read a correction under a later source. It requires:

- A fully validated, same-job V05 epoch context.
- An explicitly published `PrebindingSourceSuccessorV01` with the exact current
  source digest, correction artifact and original source-validation artifact.
- The epoch's exact basis review and parent material state, plus unchanged paid
  decision, result and state in its frozen history.
- The existing successful promotion source amendment linking the correction's
  tested source to the new successor's before-source.
- All original correction execution, ownership, hypothesis, 31-face projection,
  material-manifest and channel checks.

The private frozen-evidence validator does not authorize source execution. The
successor publisher calls it only after binding the exact historical source chain;
this avoids recursion through current epoch validation. Unknown, absent, changed
or unproven companions fail closed. A source successor adds no native or role budget,
quality acceptance, scope or user approval.

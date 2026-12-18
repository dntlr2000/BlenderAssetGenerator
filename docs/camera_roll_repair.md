# Bounded camera roll repair (2026-11-08)

This additive CameraSpec field fixes a missing camera degree of freedom. `roll_deg`
is optional, finite, and limited to [-180, 180]. Zero is omitted during serialization,
so legacy camera JSON and fingerprints remain unchanged. Nonzero roll is included
in both build provenance and QA camera fingerprints. Native QA checks the actual
camera up-vector as well as its look direction. Tampering fails closed.

The builder applies roll around camera-local +Z after the existing -Z/Y target
orientation. The screen-space suggestion basis uses the same convention.
`RevisionPlan` permits explicit first-time `set camera.roll_deg`; no unrelated
missing field is made writable. Camera-only revisions still cannot change geometry
or materials and still consume the existing authoring policy counters.

Validation: 80 focused Python tests passed; Blender 5.0.1 tested 0, -30, 45 and 180
roll degrees and rejected an actual rotation change in each case. This is camera
contract evidence, not acceptance of a rendered asset or new production authority.
No existing immutable job, receipt, mandate, budget, or acceptance is migrated.

# Candidate profile and interoperability notes

Use udif-context-experiment/0.2 for this slice only. Start with a fresh vault.
0.1 clients cannot assume wire compatibility. Reimport the source and re-review
grants, retaining prior withdrawals separately. There is no automatic migration.
Do not use reimport to restore a withdrawn permission.

* A random persistent account scope plus the exact locator supplies a provisional
  local key. Public logical and revision IDs are opaque. Locators of account and
  memory sources have different namespaces. UUIDs from account objects are
  evidence for those objects only. Never infer a shared subject from a name.
* Each revision has a payload, a digest over its UTF-8 encoding, the first input
  digest, UTC observation time and optional prior local head. An observation
  records a sighting independently. A repeated archive does not prove freshness.
  Replaying older content suspends access when it differs from the approved head.
  Retain conflicts for explicit comparison. An omission has no lifecycle effect.
* Corrections are complete owner-asserted notes, preserving the original container
  reference. They are distinct from subsequent source observations. A tied content
  digest is not an authorship claim. The head is a review candidate until approved.
  Deletion leaves an opaque suppression key. A rename cannot be inferred reliably.
* A snapshot carries all selected records and deletion markers. Subsequent changes
  are final operations per affected ID in the local journal. A reader may skip
  intermediate versions but must reject gaps in batch cursors. Withdrawing is
  reversible through a new approval. A deleted ID stays blocked. The durable reader
  retains revision fingerprints, suppression IDs and position. A new stream, a
  restored backup or a malicious producer needs additional trust and recovery
  controls. An attacker able to rewrite a batch and recompute checksums is outside
  this local transport experiment. No proof of downstream erasure is implied.
* The closed schemas are standalone Draft 7 artifacts. Python also checks digest
  and state constraints. Consider OMP identifier, rev, body and tombstone mappings
  before standardizing any new exchange syntax. Use a separately reviewed
  evidence link for cross-source associations. Keep agent instructions and skills
  as inert references to their existing formats. Do not automatically infer GHI.

## Synthetic checks

Run bridges.py with two trusted local schema files, in the order listed below.
The projections are diagnostic. Do not ship them as interoperable permission grants.

1. [PAM 1.0](https://github.com/portable-ai-memory/portable-ai-memory/blob/d634ce85f2ecce9678d93b2f664e85d6ecc3a66a/schemas/portable-ai-memory.schema.json) by Daniel Gines, [CC BY 4.0 specification](https://github.com/portable-ai-memory/portable-ai-memory/blob/master/LICENSE-SPEC). Maps the local observation to a new local memory. A normalized hash can hide case and whitespace differences.
2. [Portable Memory resource](https://github.com/MacPaw/portable-memory/blob/3ab2b418b5dedb5b00f21fac598df7b2a01f5788/Schemas/resource.schema.json). Times describe the local resource. Supply a separate payload by URI. The row alone cannot recover the body.
3. [OMP draft](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/blob/bd548ac1f2d3243a742a043742300472c09d267e/SPEC.md). Only a minimal memory object is round-tripped. No runtime, manifest or protocol conformance claim.

The test verifies exact synthetic text recovery, not lossless round-tripping of
policy, evidence or lifecycle. The scripts do not ship external schemas or SDKs.

For a local generation check run python3 interop.py WORKER ASSET_DIRECTORY with
a trusted executable that reads a story starter from stdin and emits a continuation
on stdout. The tested worker used llama2.c, stories260K and greedy sampling.
No weights, private worker, account inputs or application code are included.
The independent consumer verifies the collection and selects the one approved note.
The test checks reuse of the selected character in new output, then withdrawal,
restart, stale replay and an updated character. This is a small generative
continuation task. It provides no measure of general answer quality.

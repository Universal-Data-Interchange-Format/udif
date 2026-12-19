# Lifecycle interoperability findings

Experimental evidence, December 19, 2026. Offline tests exercise narrow
projections and local state machines. They do not certify foreign runtimes.
No imported data authorizes retrieval. Preserve original bytes and report
lost evidence before making any projection available.

## Open Memory Protocol

[Editors’ draft 0.6.1](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/blob/bd548ac1f2d3243a742a043742300472c09d267e/SPEC.md)
uses origin, UUID and rev for revision identity. The synthetic model exercises
the inline selection with copy intent and self-targeting supersedes links.
Scope the origin to the producing store. Use the recording time, never a
fabricated original creation date. Map one logical ID to one UUID and retain
revision tokens. Mapping only a final head loses competing ancestry.

| Transition | Observed in local tests | Decision for an adapter |
|---|---|---|
| Initial record and successor | Text and revision recovered, predecessor suppressed even with reversed arrival. | Preserve origin and exact links. |
| Competing branches | Two heads retained, multi-parent resolution reduces them to one. | Map expected to supersedes links. A body-free conflict alone cannot reconstruct a missing branch. |
| Selective omission | Existing head stays present. | Withhold if recipient permission is uncertain. |
| Withdraw and regrant | An empty selection cannot revoke access. Permanent retirement would break regrant. | Refuse live translation without an independent authorization channel. |
| Revision tombstone | One sibling suppressed even when replayed. | The simple UDIF delete retires an entire ID. Hold revision-only deletes for review. |
| Identifier tombstone | Applied before content, including later replay. | Preserve permanent suppression scoped to the correct authority. |

The probe rejects altered bodies and changed values under an existing
revision. The OMP checksum covers selected metadata and body. It does not
authenticate ancestry or recipient decisions. This probe omits runtime,
federation, the audit profile, arbitrary extensions and graph validation.
It must never be used to authorize untrusted exchange.

## Cross-project fixture check

The pinned [MacPaw OMP sample](https://github.com/MacPaw/portable-memory/tree/3ab2b418b5dedb5b00f21fac598df7b2a01f5788/Conformance/fixtures/omp/sample-1.2)
declares 0.6. Its file checksum and all 24 object checksums matched. All 24
objects lack rev and use identifiers outside the UUID form required by the
reviewed OMP draft. This observation applies only to this fixture. Preserve
the store's original identifiers. Do not silently invent revisions, use
checksums as IDs, or conclude that the supplying SDK cannot support other
formats. Quarantine or explicitly migrate as newly observed records after
review. Negotiate required fields in addition to version labels.

## Other lifecycle projections

- [MacPaw 1.2](https://github.com/MacPaw/portable-memory/blob/3ab2b418b5dedb5b00f21fac598df7b2a01f5788/Spec/portable-memory-spec.md).
  A synthetic resource and body-free tombstone passed the respective schemas.
  The test applies deletion before addition, then suppresses a stale resource.
  No derived copies were created. There is no proof of remote erasure,
  full bundle validation, redaction or conformance-level claim.
- [Portable AI Memory 1.0](https://github.com/portable-ai-memory/portable-ai-memory/blob/d634ce85f2ecce9678d93b2f664e85d6ecc3a66a/spec.md)
  by Daniel Gines, specification CC BY 4.0. A synthetic full export and two
  incremental documents passed the schema. The retracted object retained its
  body. A deliberate negative control applied an older update against the
  same base using only base matching and ID replacement. The resulting
  status was active. This demonstrates a limitation of that minimal merge
  strategy. It is not a finding about deployed implementations. Retain
  checkpoints and deny use until authority is re-established.

## Reproduce

Run python3 -m unittest test_lifecycle for the synthetic transitions. For
external checks use trusted local copies from the exact commits linked here.
Keep upstream material outside the repository.

1. Save the [PAM schema](https://github.com/portable-ai-memory/portable-ai-memory/blob/d634ce85f2ecce9678d93b2f664e85d6ecc3a66a/schemas/portable-ai-memory.schema.json)
   and [resource schema](https://github.com/MacPaw/portable-memory/blob/3ab2b418b5dedb5b00f21fac598df7b2a01f5788/Schemas/resource.schema.json)
   as pam.json and resource.json.
2. In a separate directory called sample place the [tombstone schema](https://github.com/MacPaw/portable-memory/blob/3ab2b418b5dedb5b00f21fac598df7b2a01f5788/Schemas/tombstone.schema.json)
   as tombstone.json alongside the pinned sample's manifest.json,
   memories.jsonl and CHECKSUMS. Preserve line endings.
3. Run from experimental/context with those locations substituted.

        python3 bridges.py /path/to/pam.json /path/to/resource.json
        python3 lifecycle.py /path/to/pam.json /path/to/resource.json /path/to/sample

External schemas and sample bytes were checked directly. No third-party SDK
was executed. For production interoperability test full deliveries with an
independent receiver and confirm enforcement after restart, expiry and restore.

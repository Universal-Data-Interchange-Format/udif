# Experimental recipient exchange contract

**Draft for review. No published UDIF version changes.** Wire identifier
`udif-context-experiment/exchange-0.3`. This independent implementation target
uses the experimental 0.2 record as an inert payload. It adds a new delivery
envelope. Neither the UDIF 2.0 schema nor the GHI schema changes. No record is
evidence of human judgment merely because it has been exchanged.

## Scope and schemas

Implement [exchange.schema.json](exchange.schema.json) (closed Draft 7), including
the embedded copy of [record.schema.json](record.schema.json), plus the rules
below. [collection.schema.json](collection.schema.json) remains a different 0.2
collection, with no recipient binding. Unknown versions, fields or operations
fail closed. Never fall back to 0.2 on failure. No automatic policy migration.

An issuer is the trusted authority for one selected stream. A recipient may
subscribe to many streams. Use one serialized writer and one private reader
state per (issuer, recipient, stream). All three are 128-bit opaque, lowercase
hex identifiers provisioned out of band. Never use an email or credential.
The host binds them to authenticated principals, a trusted issuer key or
channel, and an external recovery checkpoint. Check this binding on every batch.

An issuer assigns a persistent record ID in its own namespace. Preserve that
mapping through revisions. A source scope and exact locator are provisional
lookup evidence when provider IDs are absent. Neither names, timestamps nor
content digests resolve identity. Reuse IDs only for the same logical record.
An identical observation adds no revision. A changed source creates a candidate.
A missing path does nothing. Renames and cross-source matches require review.
Source timestamps may be absent. observed is the UTC time of local observation.
Unknown authorship stays unknown. A user correction has a new revision,
owner-asserted origin and verified=false. Never execute imported content.

## Wire and commit rules

1. Send one UTF-8 JSON object without BOM, up to 8 MiB and 1,024 operations.
   Reject duplicate keys, lone surrogates and non-integer envelope numbers.
   Numbers are positive safe integers. Embedded JSON is inert string content
   and must decode as an object without duplicate keys or nonfinite literals.
   Check record semantics per context.check. Exact UTF-8 content must match
   content_sha256. container_sha256 identifies source evidence and can only
   be independently verified with the original input. Neither digest verifies authorship.
2. The initial snapshot has sequence 1 and prior null. It may be empty.
   Subsequent batches increment by exactly one, contain at least one change
   and carry the lowercase SHA-256 of the **exact preceding envelope bytes**.
   Retain exact bytes for retries. No cross-language JSON reserialization rule
   is needed. The checkpoint is (sequence, SHA-256 of exact committed bytes).
   The empty state is (0, null). Changes must target distinct IDs in a batch.
3. Verify authenticity and recipient before mutation. Validate the entire batch
   against the prior committed state. Apply all changes, suppression records,
   revision and grant reservations, and the checkpoint atomically, or none.
   Acknowledge only the durable checkpoint. On stale delivery reject without
   mutation. A sender with a lost acknowledgement may compare the authenticated
   receiver checkpoint with the retained sequence and hash. Same sequence with
   a different digest is a fork. Freeze reads and reconcile with the issuer.
4. For each change expected is the complete sorted set of prior head revision
   IDs for that record **in this stream**, empty for unseen records. Lexical
   ASCII order, no duplicates, maximum 16 heads. Each revision ID and grant ID
   is unique in its respective stream-wide namespace. Never reuse a retired ID.
   Arrival time and latest timestamp never choose a winner.

| Operation | Required transition | Result |
|---|---|---|
| put | First sighting or existing single head, active or withdrawn. For an existing head record.previous equals that head. A first sighting may name a withheld predecessor, which is reserved. | Fresh immutable revision plus fresh grant. Active subject to host checks. |
| conflict | Active, withdrawn or conflicted. Supply a sorted strict superset of heads, reserving all new candidate revisions. | Discard visible payload and grant. No candidate text travels. Review occurs at issuer. |
| resolve | Conflicted. Match every head and supply a fresh reviewed revision and grant. previous identifies one primary parent. expected records all consumed parents. | One active head. Preserve the resolution event for lineage outside the minimal reader. |
| withdraw | Active. | Remove readable payload and grant. Retain the head and fingerprint for explicit reauthorization. |
| regrant | Withdrawn. Supply exactly the same record values, including provenance and revision, and a new grant ID. | Reauthorize this revision subject to host checks. |
| delete | Any non-deleted state, including unseen. | Remove payload and heads. Retain opaque permanent suppression and replay metadata. No later operation on that ID. |

Snapshots contain only put and delete with empty expected lists. Omit unresolved
and withdrawn content. Never treat absence as deletion. A selected stream must
receive controls for previously delivered records even after selection changes.
Do not reveal identifiers of unrelated records. Deliver each relevant transition
in order. A producer unable to supply a safe chain must withhold access and
perform reviewed recovery. A new snapshot cannot reset a live stream.

## Trust, expiry and recovery

Every released record carries a grant scoped by the envelope recipient and
issuer, record ID, revision, grant ID, purpose local-reference and exclusive
expiry in Unix seconds UTC. Execution and onward sharing are always false.
These are ceilings. The recipient **must** also obtain a current affirmative
decision from its own policy authority for every use, including cached results,
and deny on failure, uncertain time, unavailable policy or stale checkpoint.
Use separate streams for different recipients. A local withdrawal for one
recipient has no effect on another. A global deletion requires fan-out to
every affected stream. Revoke access locally before relying on remote delivery.
Remove or quarantine derived copies and caches. The wire cannot force a third
party to erase a copy or guarantee immediate offline revocation.

Authenticate all envelope bytes through an authenticated confidential channel
or a verified signature plus confidentiality. A checksum supplied alongside
untrusted bytes is insufficient. Reader.apply takes an authenticated digest
from the trusted boundary. Never compute that argument solely from untrusted
input. Verify issuer authority for the binding separately. The optional
[detached.js](detached.js) example uses detached compact [JWS](https://www.rfc-editor.org/rfc/rfc7515#appendix-F)
with the exact protected header {"alg":"Ed25519"} per [RFC 9864](https://www.rfc-editor.org/rfc/rfc9864).
Use a previously pinned public key. No message-selected keys or algorithms.
This example does not handle key rotation or certify origin, consent or authorship.

Before first import pin a currently authorized stream and bootstrap digest
through a trusted channel. Never accept an arbitrary old signed snapshot as
a new enrollment. Maintain a protected checkpoint separately from restorable
data. Compare it to local state before applying or reading. Advance it with
a durable compare-and-swap after commit and before serving or acknowledging.
On a crash between writes block reads and verify the retained bytes and latest
issuer checkpoint before completing recovery. For gaps fetch exact missing
batches. If progress cannot be established, quarantine old state, obtain a
freshly authenticated stream and reviewed snapshot, preserve all applicable
deletion and denial records, retire the old stream and invalidate caches.
Fail closed if any of these are unavailable. Reinstalling an empty database
does not prove a clean history.

## Transport bindings and error contract

| Boundary | Required behavior |
|---|---|
| File | Complete immutable bytes and authenticated receipt or detached signature. Use private storage, atomic replacement and an independent checkpoint. |
| API | Bind the authenticated principal to the stream. Carry exact bytes, preserve sequence and acknowledge the committed position. HTTP content digests alone do not authenticate. |
| MCP | An authorized host may expose selected data as a resource or a narrowly scoped read tool. Keep owner review, signing and policy credentials inaccessible to model input. Enforce authorization before every response. |

No polling, server, discovery, credential exchange or scheduler is specified.
Use [MCP authorization](https://modelcontextprotocol.io/specification/latest/basic/authorization)
where applicable. For HTTP consider [message signatures](https://www.rfc-editor.org/rfc/rfc9421)
covering a verified [content digest](https://www.rfc-editor.org/rfc/rfc9530) and request context.

Invalid input, authentication failure, unavailable authority and gaps must
produce no new visible state. Report a generic denial externally. Internally
distinguish invalid, forbidden, stale, gap, conflict and storage failures without
logging payloads. Conflict as a valid operation commits a withheld state.
The reference raises ValueError, UnicodeError, RecursionError or sqlite3.Error
on rejected deliveries. Access denial returns None or raises on trust faults.

## Reference and conformance

Run from this directory, Python 3.11 with requirements.txt installed and Node 24.

    python3 -m unittest -v
    python3 vectors.py > regenerated.json
    cmp regenerated.json conformance.synthetic.json
    node detached.js

[The synthetic vector file](conformance.synthetic.json) is a JSON array of
test wrappers. Decode each utf8 string once, encode as UTF-8, check sha256 and
apply it to the reader. Use the three repeated digits 1, 2 and 3 (32 of each)
as the trusted binding, time 1900000000, and a synthetic allow decision.
The visible field gives the expected revision of record 44444444444444444444444444444444
or null when denied. The test digest is a fixture oracle only.

Implementations must pass the seven transitions, reject modified content and
metadata, cross-recipient substitution, stale or skipped batches, bad parent
sets, expired access and post-delete restoration. Verify rollback, restart,
omission and atomic failure. Run the negative cases in test_exchange.py.
The fixture writer demonstrates formatted bytes. It does not make consent
decisions or validate prior state for the sender. Use a private state mirror
to preflight transitions. The reader assumes trusted SQLite storage and
serialized host calls. It retains fingerprints, lacks backup protection,
and supplies no real policy, key store, recipient directory or revocation service.

For 0.2 migration retain original archives and immutable revisions, reconcile
prior denials first, then construct separately authorized recipient snapshots
on fresh bindings. Never assume a legacy approval names a recipient. Keep
unsupported records private. Do not map to GHI or relabel a legacy collection.

## Signed delivery and restore checks

Run `python3 signed_demo.py` for the end-to-end synthetic example. A trusted
Node subprocess generates an ephemeral key pair, signs and verifies all seven
exact payloads locally and emits the verified digest list. Python applies the
same bytes and checks the visible revision after every delivery. This exercises
the handoff between the verifier and the reader. No key material is saved.
The same fixture process acts as both parties. It does not establish real
issuer identity or protect communications between separate machines.

The restore regression copies actual SQLite state immediately before withdrawal,
commits the withdrawal on the authoritative reader, then attempts to read the
restored copy using the external checkpoint. Reads and out-of-order writes
fail. A quarantined replay of the authenticated missing bytes reaches the
trusted position and leaves access withdrawn. Only compare against a separately
protected position when resuming service. Never replace the trusted position
with a restored database's own claim.

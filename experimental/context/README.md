# Experimental UDIF context adapter 0.2

Review proposal for local ingestion and selected interchange alongside UDIF 2.0.
No change to either published schema. No GHI claim. **Do not deploy as an agent server.**
The design preserves a source document before interpreting it.

## Reproduce with synthetic inputs

Use Python 3.11 and install the pinned jsonschema dependency from a trusted source.
Run in this directory. Do not use optimized Python for test scripts.

```sh
python3 -m pip install -r requirements.txt
python3 -m unittest -v
python3 demo.py > selected.json
python3 context.py validate selected.json
python3 -S reader.py selected.json
python3 verify_upstream.py ../..
```

The first reader is a minimal, nonpersistent example for already validated files.
Use replica.py for durable checkpoints. The optional outer 2.0 event contains
data_event.context_collection. It describes a local export, with separate explicit
local capture consent, never inferred provider consent. Default exports are standalone.

## Integration API

Import these Python modules from this directory in a trusted local worker. No
application account or vendor service is required. Use an owner-only directory,
umask 077 and an encrypted device. This example stores **plaintext** SQLite.
No remote interface, scheduler, credential manager or automatic agent access.

```python
from adapter import Adapter, VERSION, inspect_manifest, inspect_memory, inspect_account
from adapter import compare, candidate_links
from context import check, validate
from replica import Replica
import json

v = Adapter("owner.db")
# Inputs are paths selected by the owner. Supply only supported members.
summary = inspect_memory(memory_zip)
counts = v.ingest(memory_zip, "account-one")
parts = [("conversations", conversations_json), ("memories", memories_zip)]
summary = inspect_account(parts)
counts = v.import_account(parts, "account-one")
# Private owner review only. Grant just the intended document after full inspection.
versions = list(v.review(record_id))
observations = v.observations(record_id)
v.decide(record_id, "approve", revision_id)
baseline = v.export()
validate(baseline)
client = Replica("selected.db")
position = client.apply(json.dumps(baseline))
result = client.retrieve(record_id, permitted_ids, purpose="local-reference")
v.decide(record_id, "withdraw")
position = client.apply(json.dumps(v.export(position)))
```

| Operation | Contract |
|---|---|
| inspect_manifest(path) | Version 1.0 manifest → category and part tuples. No download or instruction evaluation. |
| inspect_memory(path), inspect_account(parts) | Counts only. Inspection parses locally. No database writes. |
| ingest / import_account | One stable pseudonymous account alias. Returns added, unchanged, held, blocked counts. One atomic transaction. |
| compare(old_zip,new_zip) | Identical count, changed, front_changed, missing, new and possible_moves. Only exact body bytes suggest a move. |
| candidate_links(zip, account_memory_json) | Compare stripped Markdown bodies after removing observed marker shapes. Preserves ambiguity. Does not modify data. |
| preview(id), review(id) | Metadata-only list or private owner iterator with all revisions. Calling review without an ID exposes the entire vault to its caller. |
| observations(id) | Ordered revision, container digest and UTC observation time tuples. Repeated observations do not create revisions. |
| correct(id, expected_head, text) | Owner replacement with new revision ID. Requires review. No authorship verification. |
| decide(id, action, revision) | approve selects a revision. withdraw retains private history. delete erases versions and observations and blocks that locator permanently. Never implicit. |
| search(query, permitted_ids) | Approved current content only. Trusted host supplies IDs, never the model. |
| selected(ids, scope) | One-time, single-source, approved subset with new stream. Full documents and locators included. |
| export(base=None) | Full approved stream or coalesced changes since local cursor. Use a separate vault per audience. No separate per-audience grant ledger. |
| check(record), validate(batch) | Strict shape, content digest and consistency checks. Success returns None. No signatures. |
| Replica.apply(serialized_json) | Authenticated owner channel required. Accept first snapshot then advancing, contiguous deltas. Returns persisted position. Skip polling responses where through equals the current position. A gap needs resync to a new private database after owner review. |
| Replica.retrieve(id, permitted_ids) | One record or None. Caller supplies policy context and must recheck before every use. |

Error handling is fail closed. Expect ValueError for unsupported or invalid inputs,
KeyError, TypeError or AttributeError for malformed member structures, BadZipFile,
UnicodeError, OSError and sqlite3.Error for decoding or storage faults. Suppress
exception contents at the UI boundary. Reject the entire request on error.
The command-line converter reports only exception class. Transactions protect
writes, not earlier exported copies. Use one serialized writer per vault.
Call db.close() on both objects at shutdown.

## Supported sources

* Dated Claude memory ZIP with quoted name and description front matter in UTF-8.
  Up to 32 MiB compressed, 64 MiB expanded, 2 MiB/member, 4096 regular files.
* Explicit pairs of category and local JSON or ZIP of JSON. Up to 512 MiB per
  part and 4096 members. Pass each extracted file individually if the browser
  expanded an archive. No recursive scanning or arbitrary URL retrieval. Retain
  the originals separately. Memory Markdown bytes round-trip. Account JSON objects
  are serialized with sorted keys and ASCII escapes. Their member digest refers to
  the exact original JSON bytes. Whitespace and escape spelling are not recoverable
  from normalized objects alone. Oversized sources need a streaming implementation.
* conversations preserves each complete object by UUID including parent pointers,
  nested content, opaque tools, files and attachment fields. projects and
  design_chats use distinct UUID namespaces. memories retains each path object
  plus a separate summaries record. light_metadata, frames, artifact_data,
  reflections and claude_code_cloud are opaque evidence grouped by member.
  Keep original relative member names stable when handling repeated evidence
  imports. A repeated key in one transaction aborts instead of silently overwriting.
  Manifest completeness and source account binding are caller responsibilities.

## Safety and version boundaries

Only test the model worker on generated synthetic inputs. Account evidence may
contain third-party data, tool parameters, identifiers and instructions. Do not
render active markup, fetch links, execute code, install skills or enable imported
instructions. Never send the raw archive, private review iterator or account
records to a model automatically. Validate, redact and obtain purpose-specific
approval before a real deployment. The local policy prohibits onward sharing.
The owner CLI is trusted. It is unsuitable for direct exposure to other principals.

See PROFILE.md for limits and compatibility tests. The experimental adapter is
replaceable. No production migration or public specification release is implied.

For reviewed recipient-specific delivery see [the experimental exchange contract](EXCHANGE.md). The 0.2 examples above remain local-only.

See [lifecycle interoperability](INTEROP.md) for foreign format tests and limitations.

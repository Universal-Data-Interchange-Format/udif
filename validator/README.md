# UDIF Validator

Validates UDIF 2.0 files against the official JSON Schema and performs integrity checks.

## Usage

```bash
# Validate a single file
python validate.py conversation.udif.json

# Validate all UDIF files in a directory
python validate.py /path/to/output/
```

## What It Checks

- **Schema compliance** — validates against `spec/schema/udif.schema.json`
- **Required fields** — verifies `udif`, `meta`, `platform`, `data_event` are present
- **Message structure** — checks each message has `role`, `content`, `timestamp`
- **Provenance integrity** — recomputes SHA-256 hash and compares to stored hash
- **Chain validation** — verifies provenance chain entries have required fields
- **Value ranges** — checks scores are within 1-10 bounds

## Dependencies

- Python 3.7+ (required)
- `jsonschema` (optional, recommended) — `pip install jsonschema`

Without `jsonschema`, the validator still checks required fields and provenance
but cannot perform full JSON Schema validation.

## Exit Codes

- `0` — all files valid
- `1` — one or more files invalid

## Opt-in integrity checks for UDIF 2.0

    python3 validator/validate.py --strict path/to/file.json
    python3 validator/validate.py --file-sha256 TRUSTED_HEX path/to/file.json
    python3 -m unittest discover -s tests -p test_integrity.py
    node tests/integrity.js

Default mode retains warning-based event hash checks. Strict mode requires
jsonschema, the schema, unambiguous JSON and a matching lowercase SHA-256
over data_event. It rejects absent, malformed or placeholder hashes, incomplete
chain entries and unresolved raw_payload_ref. It never fetches references.
It checks chain entry shape only. Historical bytes and signatures are not verified.
A false consent flag is allowed. This validator never grants access.

Event hashes use the existing Python json.dumps(sort_keys=True, default=str)
convention including default whitespace and ASCII escaping. The Node vector
covers one flat string event. Do not assume number formatting, Unicode sorting
or escaping is canonical across languages. RFC 8785 JCS would require an
explicit migration. It must not silently replace existing event serialization.

Event scope omits metadata, consent, provenance and inline raw_payload.
For the entire envelope pass a trusted SHA-256 of the exact original bytes
out of band. Even whitespace changes will fail. An untrusted sender can
recompute a checksum. Neither mode proves origin, authorship or consent.
An authenticated signature scheme such as RFC 7515 JWS needs a separate
trust policy, key lifecycle and evidence of what the signer attested to.

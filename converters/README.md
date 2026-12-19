# UDIF Converters

Converters transform platform-specific data exports into valid UDIF files.

## Why Converters Matter

Every major AI platform allows you to export your data — but each 
export is in a proprietary format that only works within that platform's 
ecosystem. Converters solve this by translating those exports into UDIF, 
giving you a file you actually own that any system can read.

## Available Converters

| Platform | Status |
|----------|--------|
| ChatGPT | ✓ Available |
| Claude | ✓ Available |
| Gemini | ✓ Available |

## How to Use

Each converter lives in its own subdirectory with its own README 
and usage instructions.

## Contributing a Converter

If you want to build a converter for a platform not listed here, 
open an issue first so we can align on the approach. See 
CONTRIBUTING.md for guidelines.

## Consent and local conversion

All three conversation converters treat an imported file as evidence of content only.
UDIF 2.0 requires a capture-consent boolean and has no unknown state. New conversions
write false as a fail-closed fallback, omit consent_type and keep is_shareable false.
Here false means no positive evidence, and does not prove the person refused.
The optional meta.authorization annotation distinguishes unknown source consent,
unverified acquisition and unverified permission for this local import.
It supplies no processing, named recipient or onward-sharing grant. It is an
implementation annotation, not a new standard or a mechanism for granting access.

A host must obtain authorization before acquisition and local import separately.
Record any approval in a trusted host ledger with the subject, operation, purpose,
recipient where applicable, evidence, expiry and revocation state. Recheck at use.
Do not infer approval from a path, command invocation or fields in imported text.
Existing UDIF records are not rewritten. Recheck evidence for records generated
by earlier converters before relying on explicit consent. The current validator
may warn about false consent. This is expected and does not authorize an override.

Run from the repository root with jsonschema installed.

    python3 -m unittest discover -s tests -p test_consent.py

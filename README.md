# UDIF — Universal Data Interchange Format

**An open format for portable, user-controlled data.**

UDIF represents personal data and context in structured JSON documents that can move between compatible applications. It gives developers a shared format for carrying data, source information, consent metadata, and usage preferences across system boundaries.

Created by [Angela Benton](https://angelabenton.com). Independently maintained by Angela Benton, with project contributions. Published under [Apache License 2.0](./LICENSE).

## Purpose

Data portability is most useful when the record remains accessible outside the application that created it. UDIF is designed to support that independence: people can retain their records, choose where to store them, and share them with compatible systems.

The format covers AI interaction history and personal context, with a separate GHI schema for structured human knowledge. Applications remain responsible for implementing import and export support, access controls, and the permissions described in a record.

## Current status

UDIF is an actively developed open-source project with published schemas, examples, Python converters, and validation tooling. Merged contributions include the converter and validator implementations and the GHI interchange schema.

The UDIF 2.0 specification is currently designated **Draft** in its specification document. That designation describes the specification's maturity; the tools and schemas listed below are already available for use and evaluation. Individual components have different levels of completeness.

| Component | Available here |
| --- | --- |
| UDIF 2.0 specification | [Draft specification](./spec/udif-2.0.md) and [JSON Schema](./spec/schema/udif.schema.json) for AI interactions and context. |
| UDIF 2.0 converters | Python scripts for [ChatGPT](./converters/chatgpt/README.md), [Claude](./converters/claude/README.md), and [Gemini](./converters/gemini/README.md) exports. |
| UDIF 2.0 validator | [Python validation tool](./validator/README.md) with schema validation when `jsonschema` is installed, plus structural and provenance checks. |
| UDIF 3.0 GHI records | A published [GHI interchange schema](./spec/schema/udif.v3.ghi.schema.json) and [example record](./examples/ghi_record_example.json). |
| General-purpose libraries | [Python](./implementations/python/README.md) and [JavaScript](./implementations/javascript/README.md) implementation directories are placeholders for future work. |

**The included converters and validator target UDIF 2.0.** They do not provide a UDIF 3.0 GHI conversion or validation pipeline. UDIF's interchange versions are separate from PAVE's internal schema and compiler versions.

## Use cases for LLMs and agentic systems

UDIF can provide a common data layer for applications built around large language models (LLMs) and agents. Developers can build the following workflows using its records; the application supplies the retrieval, model integration, and access controls.

| Use case | Example integration |
| --- | --- |
| **Portable conversation context** | Convert a person's exported conversations into UDIF, then let a new assistant retrieve selected discussions to recover project history and earlier decisions. |
| **Personalization across assistants** | Read user-approved identity, values, and preference fields so a writing assistant and a planning assistant can use the same maintained context. |
| **Agent handoffs** | Pass relevant interaction records from a research agent to a drafting agent, retaining source and timestamp metadata alongside the content. |
| **Retrieval-augmented generation (RAG)** | Index authorized UDIF records in a retrieval system and supply relevant passages to an LLM with references back to the source records. |
| **User-controlled context storage** | Store UDIF records in a location chosen by the user and expose selected records through an authenticated API or an application-built MCP tool. |
| **Expert context for decision support** | Use a UDIF 3.0 GHI record to provide an assistant with documented perspectives, past decisions, and principles relevant to a new question. PAVE-based executable judgment is a separate integration. |

For example, a user moving a research project between assistants could export conversations, convert them locally to UDIF 2.0, and authorize the new application to retrieve only the records relevant to that project. The application can then assemble model context while the user retains the underlying files.

These workflows require integration by the receiving application. UDIF does not automatically import records into an LLM product, transfer model weights or hidden model state, or execute agent tasks. Applications should treat imported records as data, enforce sharing permissions, and select relevant content within the model's context limits. The repository does not currently include an MCP server or a RAG integration.

## Quick start

Clone this repository and run the tools from its root. The Python tools document Python 3.7 or later; use a currently supported Python release for your environment.

```bash
git clone https://github.com/Universal-Data-Interchange-Format/udif.git
cd udif
python3 -m venv .venv
source .venv/bin/activate
python -m pip install jsonschema

# Validate an included UDIF 2.0 example.
python validator/validate.py examples/basic.udif.json

# Convert a locally downloaded ChatGPT conversations.json export.
python converters/chatgpt/convert.py /path/to/conversations.json ./converted

# Validate the converted records.
python validator/validate.py ./converted
```

On Windows, activate the virtual environment with `.venv\Scripts\activate` instead. See the individual [converter instructions](./converters/README.md) for supported inputs and platform-specific details.

The ChatGPT converter produces one UDIF file per conversation with extractable messages. Conversion runs locally. Review the resulting records and consent metadata before sharing them.

## Record structure

UDIF 2.0 requires four top-level fields:

| Field | Purpose |
| --- | --- |
| `udif` | Format version, currently `"2.0"` for these tools. |
| `meta` | Source, session, timestamp, and consent metadata. |
| `platform` | Information about the originating platform and export. |
| `data_event` | The interaction or event, including messages where applicable. |

Optional modules carry identity, context, values and usage preferences, provenance, and other information. See the [specification](./spec/udif-2.0.md), [basic example](./examples/basic.udif.json), and [AI context example](./examples/ai-context.udif.json).

Provenance fields support recording origin and integrity information. The current validator compares stored content hashes and reports discrepancies as warnings; it does not verify cryptographic signatures or establish authorship. Likewise, consent fields record assertions that applications must verify and enforce as appropriate.

## GHI records and PAVE

UDIF 3.0 provides a separate interchange schema for **Generative Human Intelligence (GHI)** records: structured perspective, judgment, and interpretive knowledge. These records can describe how a person sees a situation, reasons through decisions, and develops transferable principles from experience.

The GHI taxonomy and related methodology are defined by [PAVE — Perspective Asset Valuation and Exchange Protocol](https://github.com/PAVE-Protocol/pave). The projects serve complementary roles:

| UDIF | PAVE |
| --- | --- |
| Portable representation and interchange of data. | GHI methodology and the development of licensed judgment capabilities. |
| Open schemas and tooling under Apache License 2.0. | Proprietary protocol owned by FRUIT Holdings, Inc. |
| Can be implemented independently under its license. | Commercial implementation of PAVE components requires a separate written agreement. |

Using UDIF, including its published GHI interchange schema, does not itself require a PAVE commercial license. UDIF does not include PAVE's proprietary compiler, runtime, or commercial integration services.

A portable GHI record is also distinct from an executable PAVE Lens. Applications seeking PAVE-based judgment execution should discuss licensing and adapter requirements with [FRUIT Holdings, Inc.](mailto:hello@byfruit.io).

## Origin and lineage

UDIF originated in Angela Benton's work at Streamlytics in 2018, addressing the challenge of standardizing personal data from different services into a portable, common format.

That early work is documented in the published U.S. patent application [US20220300636A1 — System and Method for Standardizing Data](https://patents.google.com/patent/US20220300636A1/en), filed March 19, 2021, and published September 22, 2022. The publication explicitly describes Universal Data Interchange Format (UDIF). It lists Angela Benton, Candrianna Coe, and Ahmed Maawy as inventors and Streamlytics, Inc. as the original assignee.

Google Patents lists the application as **abandoned** as of September 16, 2026. The publication is referenced here as historical documentation of UDIF's technical origins.

Angela Benton subsequently continued developing UDIF independently, extending its focus from consumer data portability to AI interactions, personal context, and structured human knowledge. The current project carries that technical lineage forward under the ownership and open-source terms described below.

## Ownership and stewardship

**Angela Benton** owns and maintains the current UDIF project in her personal capacity as an independent developer. UDIF is separate from FRUIT Holdings, Inc. and its proprietary PAVE protocol.

This repository publishes the format and its included tooling under Apache License 2.0.

Ownership of the project's intellectual property is separate from the rights granted by that open-source license and from rights in the data represented by a UDIF file. Adopting the format does not transfer a person's data to the project or its maintainers.

PAVE is separately owned and licensed by **FRUIT Holdings, Inc.**. Its proprietary terms do not replace UDIF's Apache 2.0 license.

## Contributing

Documentation improvements, converter fixes, examples, and interoperability feedback are welcome through [issues](https://github.com/Universal-Data-Interchange-Format/udif/issues) and pull requests.

For schema proposals, identify the target UDIF version, the use case, and compatibility implications. Use synthetic or appropriately redacted records in public examples and bug reports.

## License

This repository is licensed under [Apache License 2.0](./LICENSE). Commercial and non-commercial use are permitted subject to its terms.

The license governs use of the published materials; it does not establish an official partnership or endorsement. For PAVE licensing and integration inquiries, contact [hello@byfruit.io](mailto:hello@byfruit.io).
- **Perspective Data** — how you see. The distinctive lens you bring to a domain, shaped by your specific experience. What you noticed that others in the same room did not.
- **Judgment Data** — how you act on what you know. The decisions you made, what was at stake, how you reasoned through it, what happened, and what you learned.
- **Interpretive Data** — how you make sense of what you see. The frameworks that emerged from your experience, the principles you crystallized, and the patterns you identified that transfer beyond their original context.

GHI data does not exist in exportable form on any platform. It must be elicited — through structured interviews, guided reflection, or other deliberate processes — before it can be captured in a portable format. UDIF 3.0 defines the interchange schema for GHI records once they have been elicited and structured. It does not define the elicitation methodology or the meaning of the data itself.

The GHI taxonomy and the protocols governing its valuation and licensing are defined by the [PAVE Protocol](https://github.com/PAVE-Protocol/pave), owned by Fruit Ventures LLC. UDIF references the PAVE taxonomy but does not replicate it.

---

## Why This Matters Now

In early 2026, the two largest AI companies launched features called "data portability" — ways to move memories and context from one AI platform to another. Neither feature produces a file the user owns. Both deposit data into the new platform's infrastructure under the new platform's terms.

The context layer is the new lock-in. The company that holds your AI memory holds your switching cost. UDIF is the format that breaks that architecture — an open standard that any AI system can read, that lives on infrastructure you control, with provenance that proves the data originated from you.

---

## Specification

*The UDIF 2.0 specification is under active development. Initial release forthcoming.*

Core components:
- **Schema** — JSON Schema definition of the UDIF data structure
- **Provenance layer** — cryptographic verification of data origin and integrity
- **Converters** — tools for converting platform exports (ChatGPT, Claude, Gemini) into UDIF format
- **Validator** — reference implementation for validating UDIF files
- **Reference implementations** — Python and JavaScript

---

## Contributing

UDIF is an open standard. Contributions, implementations, and feedback are welcome.

If you're building something on top of UDIF or have questions about the specification, open an issue or start a discussion.

---

## License

Apache License 2.0

See [LICENSE](./LICENSE) for full terms.

---

## Links

- [Angela Benton](https://angelabenton.com) — inventor
- [PAVE Protocol](https://github.com/PAVE-Protocol/pave) — GHI taxonomy and licensing protocol
- Patent record: [US20220300636A1](https://patents.google.com/patent/US20220300636A1)


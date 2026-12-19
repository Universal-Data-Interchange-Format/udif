"""No provider payload or converter invocation is evidence of a grant."""
import json
from pathlib import Path
import runpy
import unittest

from jsonschema import Draft7Validator

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "spec/schema/udif.schema.json").read_text())


class Consent(unittest.TestCase):
    def check(self, provider, payload):
        convert = runpy.run_path(str(ROOT / "converters" / provider / "convert.py"))
        payload.update(consent_granted=True, consent_type="explicit", is_shareable=True)
        doc = convert["convert_conversation"](payload)
        Draft7Validator(SCHEMA).validate(doc)
        self.assertIs(doc["meta"]["consent_granted"], False)
        self.assertNotIn("consent_type", doc["meta"])
        self.assertIs(doc["data_event"]["is_shareable"], False)
        self.assertEqual(doc["meta"]["authorization"], {
            "source_consent": "unknown", "acquisition": "unverified",
            "local_import": "unverified", "processing_grants": [],
            "recipient_grants": [], "onward_sharing": False,
        })
        self.assertTrue(doc["data_event"]["messages"])
        doc["meta"].update(consent_granted=True, consent_type="explicit")
        Draft7Validator(SCHEMA).validate(doc)

    def test_claude(self):
        self.check("claude", {"chat_messages": [{"sender": "human", "text": "hi"}]})

    def test_gemini(self):
        self.check("gemini", {"turns": [{"role": "user", "text": "hi"}]})

    def test_chatgpt(self):
        msg = {"author": {"role": "user"}, "content": {"parts": ["hi"]}}
        self.check("chatgpt", {"current_node": "a", "mapping": {"a": {"message": msg}}})

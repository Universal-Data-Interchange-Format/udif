import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from validator import validate as v


class Integrity(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "test.json"
        self.schema = v.load_schema()
        now = "2026-01-01T00:00:00Z"
        event = {"type": "file", "service": "Example", "content_title": "café"}
        self.doc = dict(udif="2.0", data_event=event,
                        meta=dict(source="test", session_id="s", timestamp=now,
                                  consent_granted=False),
                        platform=dict(name="Custom", data_format="json",
                                      source_type="file", export_date=now),
                        provenance=dict(source="test", created_at=now,
                                        hash=v.sha256_hash(event)))

    def run_check(self, **opts):
        self.path.write_text(json.dumps(self.doc))
        return v.validate_file(self.path, self.schema, **opts)["valid"]

    def test_tamper(self):
        self.assertTrue(self.run_check(strict=True))
        self.doc["data_event"]["service"] = "changed"
        self.assertTrue(self.run_check())
        self.assertFalse(self.run_check(strict=True))

    def test_absent_and_placeholder(self):
        del self.doc["provenance"]["hash"]
        self.assertFalse(self.run_check(strict=True))
        for value in ("", "placeholder", "0" * 64, None):
            self.doc["provenance"]["hash"] = value
            self.assertFalse(self.run_check(strict=True))

    def test_metadata_requires_independent_digest(self):
        self.run_check()
        h = hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.assertTrue(self.run_check(expected_file_sha256=h))
        self.doc["meta"]["consent_granted"] = True
        self.assertTrue(self.run_check(strict=True))
        self.assertFalse(self.run_check(expected_file_sha256=h))

    def test_external_and_chain(self):
        self.doc["raw_payload_ref"] = "https://example.invalid/reference"
        self.assertFalse(self.run_check(strict=True))
        del self.doc["raw_payload_ref"]
        self.doc["provenance"]["chain"] = [{"platform": "Example"}]
        self.assertFalse(self.run_check(strict=True))

    def test_ambiguous_json(self):
        for value in ('{"x":1,"x":2}', '{"x":NaN}', '[]'):
            self.path.write_text(value)
            self.assertFalse(v.validate_file(self.path, self.schema, strict=True)["valid"])

    def test_cross_language_vector(self):
        vector = json.loads(Path(__file__).with_name("integrity-vector.json").read_text())
        self.assertEqual(v.sha256_hash(vector["event"]), vector["digest"])

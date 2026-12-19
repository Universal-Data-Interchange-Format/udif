"""Synthetic local round trips. No network or downstream permissions."""
import json
from pathlib import Path
import sys
import tempfile
import unicodedata
import uuid

from jsonschema import Draft202012Validator, FormatChecker

from context import digest
from demo import demo


def pam_hash(text):
    normalized = " ".join(unicodedata.normalize("NFC", text.strip().lower()).split())
    return "sha256:" + digest(normalized.encode())


def project(note, owner):
    """Local memory view only. Foreign permissions and subject claims are not inferred."""
    text, ts = note["content"], note["observed"]
    key = str(uuid.UUID(note["id"]))
    omp = dict(identifier=key, rev=note["revision"], media_type=note["media_type"],
               created_at=ts, body=text, path=note["source"]["locator"], scope=["local"])
    pam = dict(schema="portable-ai-memory", schema_version="1.0", owner={"id":owner},
               memories=[dict(id=key, type="context", content=text, content_hash=pam_hash(text),
                              temporal=dict(created_at=ts), provenance=dict(platform="local"))])
    # Times describe a new local resource. The original source dates remain unknown.
    uri = "urn:uuid:" + key
    res = dict(id="res_" + note["id"], uri=uri, mimeType=note["media_type"],
               contentHash="sha256:" + digest(text.encode()), title="Selected note",
               summary="", created=ts, modified=ts)
    return omp, pam, res, {uri:text}


def recover(omp, pam, resource, payload):
    """Only return untrusted content, never manufacture a new grant."""
    m = pam["memories"][0]
    if pam_hash(m["content"]) != m["content_hash"]:
        raise ValueError("PAM mismatch")
    text = payload[resource["uri"]]
    if resource["contentHash"] != "sha256:" + digest(text.encode()):
        raise ValueError("resource mismatch")
    return omp["body"], m["content"], text


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as t:
        b, original = demo(t)
    note = b["changes"][0]["record"]
    o, p, r, blobs = json.loads(json.dumps(project(note, "synthetic-owner")))
    for candidate, path in zip([p,r], sys.argv[1:3]):
        Draft202012Validator(json.loads(Path(path).read_text()),
                             format_checker=FormatChecker()).validate(candidate)
    assert len(sys.argv) == 3
    assert recover(o,p,r,blobs) == (original,)*3
    print("PAM schema, resource schema and three synthetic content recoveries passed")

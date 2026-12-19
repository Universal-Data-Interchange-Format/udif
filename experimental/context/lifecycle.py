"""Offline interoperability probes only. No foreign object grants access."""
import json
import sys
import uuid
from copy import deepcopy
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from bridges import project
from context import digest, require
from vectors import record

TIME = "2026-01-01T00:00:00Z"
ORIGIN = "store:11111111-1111-4111-8111-111111111111"


def checksum(m):
    # Limited to text bodies with string metadata and no alternate encoding.
    require("body_encoding" not in m)
    fields = ("identifier", "version", "created_at", "updated_at", "media_type", "body")
    return "sha256:" + digest("\n".join(m[k] for k in fields if k in m).encode())


def memory(r, parents):
    key = str(uuid.UUID(r["id"]))
    m = dict(identifier=key, rev=r["revision"], media_type=r["media_type"],
             created_at=r["observed"], body=r["content"],
             links=[dict(rel="supersedes", target=key, rev=p) for p in parents])
    m["checksum"] = checksum(m)
    return m


def inline(rows=(), tombstones=()):
    return json.loads(json.dumps(dict(protocol_version="0.6", origin=ORIGIN,
                                     exported_at=TIME, intent="copy", selection="selection",
                                     tombstones=list(tombstones), memories=list(rows))))


class History:
    """Model only this synthetic OMP subset. Never return content for use by agents."""
    def __init__(self):
        self.retired = set()
        self.forgotten = set()
        self.rows = {}
        self.replaced = set()

    def accept(self, doc):
        pending = deepcopy(self)
        pending._apply(doc)
        self.__dict__.update(pending.__dict__)

    def _apply(self, doc):
        require(doc["origin"] == ORIGIN and doc["intent"] == "copy"
                and doc["protocol_version"] == "0.6" and doc["selection"] == "selection")
        for t in doc["tombstones"]:
            require(set(t) <= {"identifier", "rev"})
            key = t["identifier"]
            if "rev" in t:
                self.forgotten.add((key, t["rev"]))
                self.rows.pop((key, t["rev"]), None)
            else:
                self.retired.add(key)
                self.rows = {i: m for i, m in self.rows.items() if i[0] != key}
        for m in doc["memories"]:
            k, rev = m["identifier"], m["rev"]
            require(str(uuid.UUID(k)) == k and isinstance(rev, str) and rev)
            if k in self.retired or (k, rev) in self.forgotten:
                continue
            require(checksum(m) == m["checksum"])
            require(self.rows.get((k, rev), m) == m)
            for link in m["links"]:
                require(set(link) == {"target", "rev", "rel"} and
                        link["target"] == k and link["rev"] != rev and
                        link["rel"] == "supersedes")
                self.replaced.add((k, link["rev"]))
            self.rows[k, rev] = deepcopy(m)

    def heads(self, key):
        return sorted(rev for k, rev in self.rows if k == key and (k, rev) not in self.replaced)


def documents():
    a, b = record(6, "Signal amber."), record(7, "Signal green.", "6"*32)
    versions = []
    for index, (r, status) in enumerate([(a, "active"), (b, "active"), (b, "retracted")]):
        _, pam, resource, _ = project(r, "synthetic-owner")
        pam.update(export_date=f"2026-01-01T00:00:0{index}Z")
        if index:
            pam["memories"][0]["temporal"]["updated_at"] = pam["export_date"]
        pam.update(export_type="incremental" if index else "full",
                   export_id=f"test-{index}")
        if index:
            pam.update(base_export_id="test-0", since=TIME)
        pam["memories"][0]["status"] = status
        versions.append(pam)
    tomb = dict(id="tomb_test", op="delete", targetKind="resource",
                targetID=resource["id"], deletedAt=TIME, actor="test",
                derived=dict(sentenceIDs=[], factIDs=[], edgeIDs=[], entityIDs=[],
                             chunkIDs=[], episodeLinkCount=0, embeddingCacheKeys=[]))
    return versions, resource, tomb


def pam_merge(base, delta):
    require(delta["base_export_id"] == base["export_id"])
    rows = {m["id"]: m for m in base["memories"]}
    for m in delta["memories"]:
        rows[m["id"]] = m
    return dict(base, memories=list(rows.values()))


def mac_import(resources, tombs, retired):
    for t in tombs:
        require(t["targetKind"] == "resource" and t["op"] == "delete")
        retired.add(t["targetID"])
    return [r for r in resources if r["id"] not in retired]


def external(pam, resource_schema, folder):
    versions, resource, tomb = documents()
    for path, rows in [(pam, versions), (resource_schema, [resource]),
                       (folder/"tombstone.json", [tomb])]:
        validator = Draft202012Validator(json.loads(path.read_bytes()),
                                         format_checker=FormatChecker())
        for row in rows:
            validator.validate(row)
    print("PASS: 3 PAM documents, MacPaw resource and tombstone schemas")
    manifest = json.loads((folder/"manifest.json").read_bytes())
    raw = (folder/"memories.jsonl").read_bytes()
    require((folder/"CHECKSUMS").read_text().strip() == digest(raw)+"  memories.jsonl")
    rows = [json.loads(line) for line in raw.splitlines()]
    require(len(rows) == sum(manifest["portablememory.counts"].values()))
    require(all(checksum(m) == m["checksum"] for m in rows))
    def canonical(k):
        try:
            return str(uuid.UUID(k)) == k
        except ValueError:
            return False
    print("OMP fixture rows", len(rows), "valid checksums", len(rows),
          "missing rev", sum(not m.get("rev") for m in rows),
          "non-UUID identifiers", sum(not canonical(m["identifier"]) for m in rows))


if __name__ == "__main__":
    external(*(Path(p) for p in sys.argv[1:]))

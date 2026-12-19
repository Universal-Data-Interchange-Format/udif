"""Independent, persistent local consumer. No converter or provider dependency."""
import hashlib
import json
from pathlib import Path
import sqlite3
from datetime import datetime

from jsonschema import Draft7Validator

SCHEMA = json.loads(Path(__file__).with_name("collection.schema.json").read_text())
Draft7Validator.check_schema(SCHEMA)
VALIDATOR = Draft7Validator(SCHEMA)


def need(test):
    if not test:
        raise ValueError("invalid or stale delivery")


def unique(pairs):
    need(len(dict(pairs)) == len(pairs))
    return dict(pairs)


def verify(raw):
    batch = json.loads(raw, object_pairs_hook=unique)
    need(VALIDATOR.is_valid(batch))
    seen = set()
    for item in batch["changes"]:
        if item["op"] == "put":
            r = item["record"]
            key = r["id"]
            datetime.strptime(r["observed"], "%Y-%m-%dT%H:%M:%SZ")
            need(r["previous"] != r["revision"])
            need(hashlib.sha256(r["content"].encode()).hexdigest() == r["source"]["content_sha256"])
            need((r["kind"] == "correction") == (r["origin"] == "owner-asserted")
                 == (r["transform"] == "local-correction/0.2"))
            need((r["media_type"] == "application/json") == (r["transform"] == "json-object/0.2"))
            if r["media_type"] == "application/json":
                need(isinstance(json.loads(r["content"], object_pairs_hook=unique), dict))
        else:
            key = item["id"]
        need(key not in seen)
        seen.add(key)
    return batch


class Replica:
    """One authenticated owner stream per private database. Authenticate outside this reader."""
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.executescript("""
        PRAGMA secure_delete=ON;
        CREATE TABLE IF NOT EXISTS cursor_state(stream TEXT, position INTEGER);
        CREATE TABLE IF NOT EXISTS selected(id TEXT PRIMARY KEY, record TEXT);
        CREATE TABLE IF NOT EXISTS removed(id TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS history(rev TEXT PRIMARY KEY, fingerprint TEXT);
        """)

    def apply(self, raw):
        b = verify(raw)
        with self.db as db:
            db.execute("BEGIN IMMEDIATE")
            state = db.execute("SELECT stream,position FROM cursor_state").fetchone()
            if not state:
                need(b["base"] is None)
                if b["changes"]:
                    need(b["through"] > 0)
            else:
                stream, pos = state
                need(b["stream"] == stream and b["through"] > pos)
                need(b["base"] == pos and bool(b["changes"]))
            for x in b["changes"]:
                if x["op"] == "put":
                    r = x["record"]
                    key = r["id"]
                    need(not db.execute("SELECT 1 FROM removed WHERE id=?", (key,)).fetchone())
                    s = json.dumps(r, sort_keys=True)
                    h = hashlib.sha256(s.encode()).hexdigest()
                    old = db.execute("SELECT fingerprint FROM history WHERE rev=?",
                                     (r["revision"],)).fetchone()
                    need(not old or old[0] == h)
                    db.execute("INSERT OR IGNORE INTO history VALUES (?,?)", (r["revision"],h))
                    db.execute("INSERT OR REPLACE INTO selected VALUES (?,?)", (key,s))
                else:
                    db.execute("DELETE FROM selected WHERE id=?", (x["id"],))
                    if x["op"] == "delete":
                        db.execute("INSERT OR IGNORE INTO removed VALUES (?)", (x["id"],))
            db.execute("DELETE FROM cursor_state")
            db.execute("INSERT INTO cursor_state VALUES (?,?)", (b["stream"], b["through"]))
        return b["through"]

    def retrieve(self, key, permitted, purpose="local-reference"):
        if key not in permitted or purpose != "local-reference":
            return None
        row = self.db.execute("SELECT record FROM selected WHERE id=?", (key,)).fetchone()
        if not row:
            return None
        r = json.loads(row[0])
        need(r["id"] == key and r["policy"] == {"use":"local-reference","onward":False,"execute":False})
        need(hashlib.sha256(r["content"].encode()).hexdigest() == r["source"]["content_sha256"])
        return r

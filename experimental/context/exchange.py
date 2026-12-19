"""Experimental exchange, no network. Trust inputs must come from the host."""
import json
import re
import sqlite3

from context import RECORD, check, digest, require, schema, unique

PROFILE = "udif-context-experiment/exchange-0.3"
WIRE = schema("exchange")
LIMIT = 8 * 1024 * 1024
if WIRE.schema["definitions"]["record"] != {
        k: v for k, v in RECORD.schema.items() if k != "$schema"}:
    raise RuntimeError("record schema drift")


def invalid(_):
    raise ValueError("invalid number")


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False, ensure_ascii=False).encode()


def parse(raw):
    require(type(raw) is bytes and 0 < len(raw) <= LIMIT)
    b = json.loads(raw.decode("utf-8"), object_pairs_hook=unique,
                   parse_constant=invalid, parse_float=invalid)
    require(WIRE.is_valid(b))
    encode(b)  # reject lone surrogates even in metadata
    first = b["sequence"] == 1
    require(first == (b["prior"] is None) and (first or b["changes"]))
    ids = set()
    for x in b["changes"]:
        k = x.get("record", x)["id"]
        require(k not in ids and x["expected"] == sorted(x["expected"]))
        ids.add(k)
        if first:
            require(not x["expected"] and x["op"] in ("put", "delete"))
        if "record" in x:
            r = x["record"]
            check(r)
            for key in (k, r["revision"], r["previous"], r["source"]["scope"]):
                require(key is None or len(key) == 32)
            for h in ("container_sha256", "content_sha256"):
                require(len(r["source"][h]) == 64)
            if r["media_type"] == "application/json":
                json.loads(r["content"], object_pairs_hook=unique, parse_constant=invalid)
        if x["op"] == "conflict":
            require(x["heads"] == sorted(x["heads"]))
    return b


def write(binding, checkpoint, changes):
    """Return exact bytes. Retain these for retry. Host authenticates before delivery."""
    issuer, recipient, stream = binding
    seq, prior = checkpoint
    raw = encode(dict(profile=PROFILE, issuer=issuer, recipient=recipient, stream=stream,
                      sequence=seq+1, prior=prior, changes=changes))
    parse(raw)
    return raw


def fingerprint(record):
    # Local equality check only. Exchange digests always use original batch bytes.
    return digest(encode(record))


class Reader:
    """One serialized owner-controlled channel per file. No embedded trust root."""
    def __init__(self, path, binding):
        self.binding = tuple(binding)
        require(len(self.binding) == 3 and all(
            re.fullmatch("[0-9a-f]{32}", x) for x in self.binding))
        self.db = sqlite3.connect(path)
        self.db.executescript("""
        PRAGMA secure_delete=ON;
        CREATE TABLE IF NOT EXISTS channel(
            id INTEGER PRIMARY KEY CHECK(id=1), binding BLOB, seq INTEGER, hash TEXT);
        CREATE TABLE IF NOT EXISTS items(
            id TEXT PRIMARY KEY, heads TEXT, state TEXT, payload BLOB);
        CREATE TABLE IF NOT EXISTS revisions(
            rev TEXT PRIMARY KEY, owner TEXT, fingerprint TEXT);
        CREATE TABLE IF NOT EXISTS grants(id TEXT PRIMARY KEY);
        """)
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO channel VALUES(1,?,0,NULL)",
                            (encode(self.binding),))
        self.position()

    def position(self):
        binding, seq, h = self.db.execute("SELECT binding,seq,hash FROM channel").fetchone()
        require(binding == encode(self.binding))
        return seq, h

    def apply(self, raw, *, authenticated_digest, anchor):
        """Require authenticated exact payload digest AND independent prior position."""
        require(type(raw) is bytes and len(raw) <= LIMIT and digest(raw) == authenticated_digest)
        b = parse(raw)
        require(tuple(b[k] for k in ("issuer", "recipient", "stream")) == self.binding)
        with self.db as db:
            db.execute("BEGIN IMMEDIATE")
            seq, h = self.position()
            require((seq, h) == anchor)
            require((seq+1, h) == (b["sequence"], b["prior"]))
            for x in b["changes"]:
                self._change(x)
            db.execute("UPDATE channel SET seq=?, hash=?", (seq+1, authenticated_digest))
        return seq+1, authenticated_digest

    def _change(self, x):
        op = x["op"]
        k = x.get("record", x)["id"]
        db = self.db
        row = db.execute("SELECT heads,state FROM items WHERE id=?", (k,)).fetchone()
        heads, state = (json.loads(row[0]), row[1]) if row else ([], "new")
        require(state != "delete" and heads == x["expected"])
        payload = None
        if op == "withdraw":
            require(state == "active")
        elif op == "delete":
            heads = []
        elif op == "conflict":
            require(state in ("active", "withdraw", "conflict"))
            require(set(heads) < set(x["heads"]))
            for rev in set(x["heads"]) - set(heads):
                db.execute("INSERT INTO revisions VALUES(?,?,NULL)", (rev, k))
            heads = x["heads"]
        else:
            r, grant = x["record"], x["grant"]
            rev, prev = r["revision"], r["previous"]
            db.execute("INSERT INTO grants VALUES(?)", (grant["id"],))
            fp = fingerprint(r)
            if op == "regrant":
                require(state == "withdraw" and heads == [rev])
                require(db.execute("SELECT owner,fingerprint FROM revisions WHERE rev=?",
                                   (rev,)).fetchone() == (k, fp))
            else:
                if op == "resolve":
                    require(state == "conflict" and prev in heads)
                else:
                    require(state != "conflict" and (not heads or heads == [prev]))
                    if not heads and prev:
                        # A withheld predecessor is a reserved reference, never a future head.
                        db.execute("INSERT INTO revisions VALUES(?,?,NULL)", (prev, k))
                db.execute("INSERT INTO revisions VALUES(?,?,?)", (rev, k, fp))
            heads, op, payload = [rev], "active", encode(x)
        db.execute("INSERT OR REPLACE INTO items VALUES(?,?,?,?)",
                   (k, json.dumps(heads), op, payload))

    def read(self, key, *, anchor, recipient, purpose, now, authorize):
        """Host supplies the current trusted time, checkpoint and live policy function."""
        require(type(now) is int and now >= 0)
        if recipient != self.binding[1] or purpose != "local-reference":
            return None
        require(anchor == self.position())
        row = self.db.execute("SELECT payload FROM items WHERE id=?", (key,)).fetchone()
        if not row or not row[0]:
            return None
        x = json.loads(row[0])
        r, g = x["record"], x["grant"]
        check(r)
        require(r["id"] == key)
        if now >= g["expires"] or authorize(self.binding, key, r["revision"],
                                            g["id"], purpose) is not True:
            return None
        return r

"""Offline experimental interchange. The invoking OS user is the vault owner."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import unicodedata
import uuid
import zipfile

from jsonschema import Draft7Validator


def schema(key):
    doc = json.loads(Path(__file__).with_name(key + ".schema.json").read_text())
    Draft7Validator.check_schema(doc)
    return Draft7Validator(doc)


RECORD, COLLECTION = map(schema, ("record", "collection"))
if COLLECTION.schema["properties"]["changes"]["items"]["oneOf"][0]["properties"]["record"] != {
        k: v for k, v in RECORD.schema.items() if k != "$schema"}:
    raise RuntimeError("schema drift")


def require(value):
    if not value:
        raise ValueError("invalid data, cursor or operation")


def stamp():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def uid():
    return uuid.uuid4().hex


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result)
        result[key] = value
    return result


def check(r):
    require(RECORD.is_valid(r))
    datetime.strptime(r["observed"], "%Y-%m-%dT%H:%M:%SZ")
    require(r["revision"] != r["previous"])
    is_json = r["transform"] == "json-object/0.2"
    require(is_json == (r["media_type"] == "application/json"))
    if is_json:
        require(isinstance(json.loads(r["content"], object_pairs_hook=unique), dict))
    require((r["kind"] == "correction") == (r["origin"] == "owner-asserted")
            == (r["transform"] == "local-correction/0.2"))
    require(digest(r["content"].encode()) == r["source"]["content_sha256"])


def validate(bundle):
    require(COLLECTION.is_valid(bundle))
    require(bundle["base"] is None or bundle["base"] <= bundle["through"])
    seen = set()
    for item in bundle["changes"]:
        if item["op"] == "put":
            check(item["record"])
            key = item["record"]["id"]
        else:
            key = item["id"]
        require(key not in seen)
        seen.add(key)


def parse(path):
    # No extraction, Markdown rendering, YAML constructors or remote resolution.
    with open(path, "rb") as f:
        require(os.fstat(f.fileno()).st_size <= 32*1024**2)
        data = f.read(32*1024**2 + 1)
    require(len(data) <= 32*1024**2)
    import io
    files = {}
    roots = set()
    canonical = set()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        require(0 < len(z.infolist()) <= 4096)
        require(sum(i.file_size for i in z.infolist()) <= 64*1024**2)
        for i in z.infolist():
            require(i.orig_filename == i.filename and not (i.flag_bits & 1))
            require(stat.S_IFMT(i.external_attr >> 16) in (0, stat.S_IFREG))
            require(i.file_size <= 2*1024**2 and i.compress_type in (0, 8))
            parts = i.filename.split("/")
            require(len(parts) >= 2 and all(p not in ("", ".", "..") for p in parts))
            require("\\" not in i.filename and all(ord(c) >= 32 for c in i.filename))
            root, *tail = parts
            roots.add(root)
            require(re.fullmatch(r"claude-memory-\d{4}-\d\d-\d\d", root))
            datetime.strptime(root[-10:], "%Y-%m-%d")
            loc = "/".join(tail)
            require(loc.endswith(".md") and loc not in files)
            require(loc == "profile.md" or (len(tail) > 1 and
                    tail[0] in {"people", "projects", "topics", "areas"}))
            value = z.read(i).decode("utf-8")
            # Parse only this observed subset. Raw text is the canonical content.
            lines = value.splitlines()
            require(len(lines) >= 4 and lines[0] == lines[3] == "---")
            for line, key in zip(lines[1:3], ("name", "description")):
                require(line.startswith(key + ": "))
                require(isinstance(json.loads(line[len(key)+2:]), str))
            norm = unicodedata.normalize("NFC", loc).casefold()
            require(norm not in canonical)
            canonical.add(norm)
            files[loc] = value
    require(len(roots) == 1)
    return digest(data), files


class Vault:
    def __init__(self, path=":memory:"):
        self.db = db = sqlite3.connect(path)
        db.execute("PRAGMA secure_delete=ON")
        db.executescript("""
        CREATE TABLE IF NOT EXISTS info(stream TEXT);
        CREATE TABLE IF NOT EXISTS sources(alias TEXT PRIMARY KEY,scope TEXT UNIQUE);
        CREATE TABLE IF NOT EXISTS docs(id TEXT PRIMARY KEY,k TEXT UNIQUE,
            head TEXT, state TEXT, last_seen TEXT);
        CREATE TABLE IF NOT EXISTS versions(rev TEXT PRIMARY KEY,id TEXT,
            hash TEXT,payload TEXT);
        CREATE TABLE IF NOT EXISTS observations(seq INTEGER PRIMARY KEY, id TEXT,
            rev TEXT, archive TEXT, observed TEXT);
        CREATE TABLE IF NOT EXISTS journal(seq INTEGER PRIMARY KEY AUTOINCREMENT,
            id TEXT,op TEXT);
        INSERT INTO info SELECT lower(hex(randomblob(16))) WHERE NOT EXISTS(SELECT 1 FROM info);
        """)
        self.stream = self.one("SELECT stream FROM info")[0]

    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def log(self, key, op):
        self.db.execute("INSERT INTO journal(id,op) VALUES(?,?)", (key, op))

    def ingest(self, path, alias):
        require(re.fullmatch(r"[\w.-]{1,64}", alias))
        archive, files = parse(path)
        return self._record(alias, [(loc, value, archive, "memory", False)
                                    for loc, value in files.items()])

    def _record(self, alias, entries):
        require(re.fullmatch(r"[\w.-]{1,64}", alias))
        now = stamp()
        counts = dict(added=0, unchanged=0, held=0, blocked=0)
        with self.db as db:
            db.execute("INSERT OR IGNORE INTO sources VALUES(?,?)", (alias, uid()))
            scope = self.one("SELECT scope FROM sources WHERE alias=?", alias)[0]
            def observe(key, revision, archive):
                db.execute("INSERT INTO observations(id,rev,archive,observed) VALUES(?,?,?,?)",
                           (key, revision, archive, now))
            for loc, value, archive, kind, as_json in entries:
                token = digest((scope + "\0" + loc).encode())
                h = digest(value.encode())
                row = self.one("SELECT id, head, state FROM docs WHERE k=?", token)
                if row:
                    key, previous, state = row
                    if state == "deleted":
                        counts["blocked"] += 1
                        continue
                    db.execute("UPDATE docs SET last_seen=? WHERE id=?", (now, key))
                    if self.one("SELECT hash FROM versions WHERE rev=?", previous)[0] == h:
                        observe(key, previous, archive)
                        counts["unchanged"] += 1
                        continue
                    counts["held"] += 1
                    if state == "approved":
                        self.log(key, "withdraw")
                    # A previously seen non-head value might be a replay.
                    known = self.one("SELECT rev FROM versions WHERE id=? AND hash=?", key, h)
                    db.execute("UPDATE docs SET state='review' WHERE id=?", (key,))
                    if known:
                        observe(key, known[0], archive)
                        continue
                else:
                    counts["added"] += 1
                    key, previous = uid(), None
                    db.execute("INSERT INTO docs VALUES(?,?,NULL,'review',?)", (key,token,now))
                rev = uid()
                record = dict(id=key, revision=rev, previous=previous, kind=kind,
                    origin="unknown", verified=False, observed=now,
                    transform="markdown-preserve/0.1", media_type="text/markdown;charset=utf-8",
                    source=dict(provider="Claude",scope=scope,locator=loc,
                        group="profile" if loc=="profile.md" else loc.split("/")[0],
                        container_sha256=archive,content_sha256=h),
                    content=value, policy=dict(use="local-reference",onward=False,execute=False))
                if as_json:
                    record.update(transform="json-object/0.2", media_type="application/json")
                observe(key, rev, archive)
                check(record)
                db.execute("INSERT INTO versions VALUES(?,?,?,?)",(rev,key,h,json.dumps(record)))
                db.execute("UPDATE docs SET head=? WHERE id=?",(rev,key))
        return counts

    def observations(self, key):
        return list(self.db.execute("SELECT rev,archive,observed FROM observations "
                                    "WHERE id=? ORDER BY seq", (key,)))

    def correct(self, key, expected, text):
        """Owner supplies a complete replacement note, withheld pending approval."""
        require(isinstance(text, str) and 0 < len(text.encode()) <= 2*1024**2)
        with self.db as db:
            db.execute("BEGIN IMMEDIATE")
            row = self.one("SELECT head,state FROM docs WHERE id=?", key)
            require(row and row[0] == expected and row[1] != "deleted")
            item = json.loads(self.one("SELECT payload FROM versions WHERE rev=?", expected)[0])
            check(item)
            rev = uid()
            h = digest(text.encode())
            item.update(revision=rev, previous=expected, observed=stamp(), kind="correction",
                        content=text, origin="owner-asserted", transform="local-correction/0.2",
                        media_type="text/markdown;charset=utf-8")
            # container hash still identifies the originating evidence.
            item["source"]["content_sha256"] = h
            check(item)
            db.execute("INSERT INTO versions VALUES(?,?,?,?)",(rev,key,h,json.dumps(item)))
            db.execute("UPDATE docs SET head=?,state='review' WHERE id=?", (rev,key))
            if row[1] == "approved":
                self.log(key, "withdraw")
            return rev

    def review(self, key=None):
        # Owner-only, includes confidential and superseded versions.
        for state, head, seen, raw in self.db.execute("""SELECT state,head,last_seen,payload
            FROM docs JOIN versions USING(id) WHERE (? IS NULL OR docs.id=?)""",(key,key)):
            r = json.loads(raw)
            check(r)
            yield dict(state=state, current=r["revision"]==head, last_seen=seen, record=r)

    def decide(self, key, action, rev=None):
        require(action in ("approve","withdraw","delete"))
        with self.db as db:
            db.execute("BEGIN IMMEDIATE")
            row = self.one("SELECT head,state FROM docs WHERE id=?",key)
            require(row and row[1] != "deleted")
            head, state = row
            if action == "approve":
                raw = self.one("SELECT payload FROM versions WHERE id=? AND rev=?",key,rev)
                require(raw)
                check(json.loads(raw[0]))
                db.execute("UPDATE docs SET state='approved',head=? WHERE id=?",(rev,key))
                self.log(key,"put")
            elif action == "withdraw":
                db.execute("UPDATE docs SET state='review' WHERE id=?",(key,))
                if state == "approved":
                    self.log(key,"withdraw")
            else:
                db.execute("DELETE FROM observations WHERE id=?", (key,))
                db.execute("DELETE FROM versions WHERE id=?", (key,))
                db.execute("UPDATE docs SET state='deleted',head=NULL,last_seen=NULL WHERE id=?",(key,))
                self.log(key,"delete")

    def search(self, query, allowed, purpose="local-reference"):
        require(query.strip() and 0 < len(allowed) <= 100)
        if purpose != "local-reference":
            return []
        out = []
        for key in sorted(set(allowed)):
            row = self.one("""SELECT payload FROM docs JOIN versions USING(id)
              WHERE id=? AND state='approved' AND rev=head""",key)
            if row:
                r = json.loads(row[0])
                check(r)
                if query.casefold() in r["content"].casefold():
                    out.append(dict(id=key,revision=r["revision"],text=r["content"]))
        return out

    def export(self, base=None):
        # One owner-controlled stream of approved records. No raw review history.
        with self.db:
            self.db.execute("BEGIN")
            end = self.one("SELECT coalesce(max(seq),0) FROM journal")[0]
            require(base is None or 0 <= base <= end)
            changes = []
            sql = """SELECT id,op FROM journal WHERE seq IN
                (SELECT max(seq) FROM journal WHERE seq>? GROUP BY id) ORDER BY seq"""
            for key,op in self.db.execute(sql,(base or 0,)):
                if op == "put":
                    raw = self.one("""SELECT payload FROM docs JOIN versions USING(id)
                        WHERE id=? AND state='approved' AND rev=head""",key)
                    require(raw)
                    changes.append(dict(op=op,record=json.loads(raw[0])))
                elif base is not None or op == "delete":
                    changes.append(dict(op=op,id=key))
            result = dict(profile="udif-context-experiment/0.2",stream=self.stream,
                        base=base,through=end,changes=changes)
            validate(result)
            return result


def carrier(bundle, *, capture_consent):
    # This event describes the owner's local export, never the source ZIP's time.
    require(capture_consent is True)
    validate(bundle)
    now = stamp()
    event = dict(type="context_export",service="Local context exporter",
                 is_shareable=False,context_collection=bundle)
    h = digest(json.dumps(event,sort_keys=True,default=str).encode())
    return dict(udif="2.0",
        meta=dict(source="Local context exporter",generator="context/0.2",
                  session_id=uid(),timestamp=now,consent_granted=True,consent_type="explicit"),
        platform=dict(name="Custom",data_format="json",source_type="file",export_date=now),
        data_event=event,provenance=dict(source="Local context exporter",created_at=now,hash=h))


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser()
    p.add_argument("--db",default="context.sqlite")
    sub = p.add_subparsers(dest="cmd",required=True)
    c = sub.add_parser("import")
    c.add_argument("zip")
    c.add_argument("--source",required=True)
    c = sub.add_parser("review")
    c.add_argument("id",nargs="?")
    for name in ("approve","withdraw","delete"):
        c = sub.add_parser(name)
        c.add_argument("id")
        if name=="approve":
            c.add_argument("revision")
    c = sub.add_parser("search")
    c.add_argument("query")
    c.add_argument("--id",action="append",required=True)
    c = sub.add_parser("export")
    c.add_argument("file")
    c.add_argument("--since",type=int)
    c.add_argument("--v2-with-explicit-capture-consent",action="store_true")
    sub.add_parser("validate").add_argument("file")
    a = p.parse_args()
    if a.cmd=="validate":
        validate(json.loads(Path(a.file).read_text(encoding="utf-8"),object_pairs_hook=unique))
        return {"valid":True}
    v = Vault(a.db)
    if a.cmd=="import":
        return v.ingest(a.zip,a.source)
    if a.cmd=="review":
        return list(v.review(a.id))
    if a.cmd=="search":
        return v.search(a.query,a.id)
    if a.cmd=="export":
        data = v.export(a.since)
        obj = carrier(data,capture_consent=True) if a.v2_with_explicit_capture_consent else data
        with open(a.file,"x",encoding="utf-8") as f:
            json.dump(obj,f,indent=2)
        return {"through":data["through"],"changes":len(data["changes"])}
    v.decide(a.id,a.cmd,getattr(a,"revision",None))
    return {"ok":True}


if __name__=="__main__":
    try:
        print(json.dumps(main(),ensure_ascii=True))
    except Exception as exc:
        raise SystemExit("Stopped safely. Check input, permissions and format ("+type(exc).__name__+").")

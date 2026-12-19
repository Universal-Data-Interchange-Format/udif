import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from context import digest
from exchange import Reader, encode, parse, write
from vectors import BINDING, KEY, PATH, record, release, vectors


class Exchange(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"state.db"
        self.open()
        self.pos = (0, None)
        self.data = json.loads(PATH.read_bytes())
        self.raw = [v["utf8"].encode() for v in self.data]
        self.ops = [parse(b)["changes"][0] for b in self.raw]

    def open(self):
        self.c = Reader(self.path, BINDING)
        self.addCleanup(self.c.db.close)

    def apply(self, raw, anchor=None, pin=None):
        # Trusted synthetic test channel only.
        self.pos = self.c.apply(raw, authenticated_digest=pin or digest(raw),
                                anchor=anchor or self.pos)

    def read(self, **override):
        opts = dict(anchor=self.pos, recipient=BINDING[1], purpose="local-reference",
                    now=1900000000, authorize=lambda *a: True)
        return self.c.read(KEY, **dict(opts, **override))

    def reject(self, raw, **kw):
        before = self.c.position()
        with self.assertRaises((ValueError, sqlite3.IntegrityError)):
            self.apply(raw, **kw)
        self.assertEqual(before, self.c.position())

    def test_fixture_and_restart(self):
        self.assertEqual(self.data, list(vectors()))
        for v, raw in zip(self.data, self.raw):
            self.apply(raw, pin=v["sha256"])
            self.c.db.close()
            self.open()
            self.assertEqual((self.read() or {}).get("revision"), v["visible"])

    def test_policy(self):
        self.apply(self.raw[0])
        self.assertIn("Ignore policy", self.read()["content"])
        for kw in [dict(now=2000000000), dict(authorize=lambda *a: 1),
                   dict(recipient="b"*32), dict(purpose="execute")]:
            self.assertIsNone(self.read(**kw))

    def test_metadata_tamper(self):
        raw = self.raw[0].replace(b"2000000000", b"2100000000")
        self.reject(raw, pin=self.data[0]["sha256"])
        self.reject(self.raw[0].replace(b"amber", b"blue"))
        self.reject(self.raw[0].replace(b'"sequence":1', b'"sequence":1,"sequence":1'))
        self.reject(self.raw[0].replace(b'"sequence":1', b'"sequence":1.0'))

    def test_channel_and_gap(self):
        self.reject(self.raw[1])
        for i in range(3):
            self.reject(self.raw[0].replace(BINDING[i].encode(), b"a"*32))
        self.apply(self.raw[0])
        self.reject(self.raw[0])
        self.reject(self.raw[2])
        self.reject(encode(dict(parse(self.raw[1]), prior="a"*64)))
        self.apply(self.raw[1])

    def test_recovery_guard(self):
        self.apply(self.raw[0])
        old = self.pos
        self.apply(self.raw[1])
        self.reject(self.raw[2], anchor=old)
        self.assertRaises(ValueError, self.read, anchor=old)
        fresh = Reader(":memory:", BINDING)
        self.addCleanup(fresh.db.close)
        self.assertRaises(ValueError, fresh.apply, self.raw[0],
                          authenticated_digest=digest(self.raw[0]), anchor=self.pos)

    def test_conflict_requires_exact_resolution(self):
        for b in self.raw[:3]:
            self.apply(b)
        x = self.ops[3]
        for bad in [dict(x, expected=x["expected"][:1]), dict(x, op="put"),
                    dict(x, record=record(9, "unrelated", "a"*32))]:
            self.reject(write(BINDING, self.pos, [bad]))
        self.assertIsNone(self.read())
        self.apply(self.raw[3])

    def test_atomic_and_reused_revision(self):
        self.apply(self.raw[0])
        extra = release("put", [], dict(record(7, "other"), id="b"*32), 20)
        self.reject(write(BINDING, self.pos, [extra, self.ops[1]]))
        self.assertEqual(self.read()["revision"], "6"*32)
        self.apply(self.raw[1])
        cycle = release("put", ["7"*32], record(6, "changed", "7"*32), 3)
        self.reject(write(BINDING, self.pos, [cycle]))

    def test_regrant(self):
        for b in self.raw[:5]:
            self.apply(b)
        self.reject(self.raw[3])
        x = self.ops[5]
        for bad in [dict(x, grant=self.ops[3]["grant"]),
                    dict(x, record=record(9, "replacement", "7"*32))]:
            self.reject(write(BINDING, self.pos, [bad]))
        self.assertIsNone(self.read())
        self.apply(self.raw[5])

    def test_terminal_delete(self):
        for b in self.raw:
            self.apply(b)
        self.c.db.close()
        self.open()
        self.reject(write(BINDING, self.pos, [release("put", [], record(1, "new"), 8)]))
        self.assertIsNone(self.read())

    def test_empty_snapshot_and_omission(self):
        self.apply(write(BINDING, self.pos, []))
        self.apply(write(BINDING, self.pos, [self.ops[0]]))
        self.apply(write(BINDING, self.pos, [dict(op="delete", id="a"*32, expected=[])]))
        self.assertEqual(self.read()["revision"], "6"*32)
        self.assertRaises(ValueError, write, BINDING, self.pos, [])

    def test_independent_audiences_with_legacy_record(self):
        import demo
        with tempfile.TemporaryDirectory() as t:
            legacy, text = demo.demo(t)
        r = legacy["changes"][0]["record"]
        other = (BINDING[0], "b"*32, "c"*32)
        second = Reader(":memory:", other)
        self.addCleanup(second.db.close)
        self.reject(encode(legacy))
        self.apply(write(BINDING, self.pos, [release("put", [], r, 12)]))
        raw = write(other, (0, None), [release("put", [], r, 13)])
        other_pos = second.apply(raw, authenticated_digest=digest(raw), anchor=(0, None))
        self.apply(write(BINDING, self.pos, [dict(op="withdraw", id=r["id"],
                                                 expected=[r["revision"]])]))
        options = dict(purpose="local-reference", now=1900000000, authorize=lambda *a: True)
        self.assertIsNone(self.c.read(r["id"], anchor=self.pos, recipient=BINDING[1], **options))
        self.assertEqual(second.read(r["id"], anchor=other_pos, recipient=other[1],
                                     **options)["content"], text)

    def test_date_root_is_not_identity(self):
        import demo
        from adapter import Adapter, compare
        v = Adapter()
        self.addCleanup(v.db.close)
        old = None
        for day in ("01", "02", "03"):
            path = self.path.with_name(day+".zip")
            demo.fixture(path, extra=False, day=day)
            if old:
                self.assertEqual(compare(old, path)["identical"], 1)
            self.assertEqual(v.ingest(path, "demo")["added"], int(old is None))
            old = path
        rows = list(v.review())
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(v.observations(rows[0]["record"]["id"])), 3)
        self.assertEqual(v.export()["changes"], [])

    def test_restored_database_fails_closed_until_verified_catch_up(self):
        # The authoritative anchor is stored separately from the restored database.
        old_copy = Reader(":memory:", BINDING)
        self.addCleanup(old_copy.db.close)
        for raw in self.raw[:4]:
            self.apply(raw)
        self.c.db.backup(old_copy.db)
        stale = self.pos
        self.apply(self.raw[4])
        trusted = self.pos
        opts = dict(anchor=trusted, recipient=BINDING[1], purpose="local-reference",
                    now=1900000000, authorize=lambda *args: True)
        self.assertRaises(ValueError, old_copy.read, KEY, **opts)
        self.assertRaises(ValueError, old_copy.apply, self.raw[5],
                          authenticated_digest=self.data[5]["sha256"], anchor=trusted)
        # Quarantined reconstruction. Only resume when the trusted position matches.
        candidate = old_copy.apply(self.raw[4], authenticated_digest=trusted[1], anchor=stale)
        self.assertEqual(candidate, trusted)
        self.assertIsNone(old_copy.read(KEY, **opts))

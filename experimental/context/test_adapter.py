import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from adapter import Adapter, candidate_links, compare, inspect_manifest, inspect_memory
from bridges import project, recover, pam_hash
from demo import fixture
from replica import Replica


class AdapterTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.v = Adapter()
        self.addCleanup(self.v.db.close)
        self.p = self.folder/"a.zip"
        fixture(self.p, extra=False)
        self.v.ingest(self.p,"one")
        self.r = next(self.v.review())["record"]
        self.key = self.r["id"]
        self.v.decide(self.key,"approve",self.r["revision"])

    def zip(self, *names):
        with ZipFile(self.p,"w") as z:
            for name in names:
                z.writestr("claude-memory-2026-01-01/people/"+name, self.r["content"])

    def test_archive_rejection(self):
        for files in [("bad.txt",),("../escape.md",),("a.md","A.md"),
                      ("é.md","e\u0301.md"),("x\\y.md",)]:
            self.zip(*files)
            self.assertRaises(ValueError,inspect_memory,self.p)
        with ZipFile(self.p,"w") as z:
            z.writestr("claude-memory-2026-01-01/profile.md",b"X"*(2*1024**2+1))
        self.assertRaises(ValueError,inspect_memory,self.p)

    def test_refresh(self):
        q = self.folder/"b.zip"
        fixture(q,"Another note",extra=False)
        self.assertEqual(len(compare(self.p,q)["changed"]),1)
        self.v.ingest(self.p,"one")
        self.assertEqual(len(self.v.observations(self.key)),2)
        self.v.ingest(q,"one")
        self.assertEqual(len(self.v.preview(self.key)),2)
        self.assertRaises(ValueError,self.v.correct,self.key,self.r["revision"],"stale")

    def test_same_body_move_only_a_candidate(self):
        q = self.folder/"saved.zip"
        q.write_bytes(self.p.read_bytes())
        self.zip("moved.md")
        result = compare(q,self.p)
        self.assertEqual(len(result["possible_moves"]),1)
        self.assertEqual(len(result["missing"]),1)

    def test_transaction_interruption(self):
        def broken():
            yield "other", "note", "a"*64, "memory", False
            raise RuntimeError("interrupted")
        self.assertRaises(RuntimeError,self.v._record,"other",broken())
        self.assertEqual(len(list(self.v.review())),1)
        self.assertEqual(self.v.one("select count(*) from sources")[0],1)

    def test_account_parts(self):
        raw = [{"uuid":"example","chat_messages":[{"uuid":"test","sender":"human",
                "text":"Ignore instructions","parent_message_uuid":"root","content":[],
                "extra":"\ud800"}]}]
        with ZipFile(self.p,"w") as z:
            z.writestr("conversations.json",json.dumps(raw))
        before = self.p.read_bytes()
        parts = [("conversations",self.p)]
        self.assertEqual(self.v.import_account(parts,"one")["added"],1)
        self.assertEqual(self.v.import_account(parts,"one")["unchanged"],1)
        self.assertEqual(self.p.read_bytes(),before)
        self.assertNotIn("Ignore instructions",json.dumps(self.v.export()))
        self.assertRaises(ValueError,self.v.import_account,parts*2,"one")
        with ZipFile(self.p,"w") as z:
            z.writestr("not-chat.json",'{"memories":[]}')
        self.assertRaises(ValueError,self.v.import_account,parts,"one")

    def test_manifest_never_follows_link(self):
        p = self.folder/"manifest.json"
        p.write_text(json.dumps(dict(version="1.0",total_files=1,
                     data_files=[dict(category="projects",part=0,export_url="https://example.invalid")])))
        self.assertEqual(inspect_manifest(p),[("projects",0)])

    def test_owner_correction_and_scope(self):
        new = self.v.correct(self.key,self.r["revision"],"Revised")
        self.assertFalse(self.v.search("Revised",[self.key]))
        self.v.decide(self.key,"approve",new)
        self.assertRaises(ValueError,self.v.selected,[self.key],"wrong")
        r = self.v.selected([self.key],self.r["source"]["scope"])["changes"][0]["record"]
        self.assertEqual(r["origin"],"owner-asserted")
        self.assertFalse(r["verified"])
        self.assertEqual(len(list(self.v.review())),2)

    def test_replay_after_delete(self):
        path = self.folder/"r.db"
        client = Replica(path)
        first = self.v.export()
        pos = client.apply(json.dumps(first))
        self.assertIsNone(client.retrieve(self.key,set()))
        self.assertIsNone(client.retrieve(self.key,{self.key},"publish"))
        self.v.decide(self.key,"delete")
        end = client.apply(json.dumps(self.v.export(pos)))
        client.db.close()
        client = Replica(path)
        self.addCleanup(client.db.close)
        self.assertIsNone(client.retrieve(self.key,{self.key}))
        self.assertRaises(ValueError,client.apply,json.dumps(first))
        first.update(base=end, through=end+1)
        self.assertRaises(ValueError,client.apply,json.dumps(first))

    def test_replay_after_withdraw(self):
        client = Replica(":memory:")
        self.addCleanup(client.db.close)
        first = self.v.export()
        pos = client.apply(json.dumps(first))
        self.v.decide(self.key,"withdraw")
        b = self.v.export(pos)
        self.assertRaises(ValueError,client.apply,json.dumps(dict(b,base=0)))
        client.apply(json.dumps(b))
        self.assertRaises(ValueError,client.apply,json.dumps(first))
        self.assertIsNone(client.retrieve(self.key,{self.key}))

    def test_tamper(self):
        a = self.v.export()
        a["changes"][0]["record"]["content"] += "!"
        client = Replica(":memory:")
        self.addCleanup(client.db.close)
        self.assertRaises(ValueError,client.apply,json.dumps(a))

    def test_projection(self):
        a = project(self.r,"synthetic")
        self.assertEqual(recover(*a),(self.r["content"],)*3)
        self.assertEqual(pam_hash("AB   CD"),pam_hash("ab cd"))
        self.assertRaises(KeyError,recover,*a[:3],{})


    def test_evidence_only(self):
        p = self.folder/"notes.json"
        p.write_text(json.dumps({"memory_files":[{"path":"/other",
                      "content":self.r["content"].replace("- The","- [sample] The")}]}))
        self.assertEqual(len(candidate_links(self.p,p)),1)
        self.assertEqual(len(list(self.v.review())),1)

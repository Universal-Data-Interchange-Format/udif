"""Synthetic lifecycle comparisons, not a claim of vendor conformance."""
import unittest

from lifecycle import History, inline, memory, documents, mac_import, pam_merge
from vectors import record, vectors
from exchange import parse


class Lifecycle(unittest.TestCase):
    def setUp(self):
        self.h = History()
        self.a = memory(record(6, "amber"), [])
        self.b = memory(record(7, "green"), ["6"*32])
        self.c = memory(record(8, "red"), ["6"*32])
        self.k = self.a["identifier"]

    def test_omp_fork_resolution_round_trip(self):
        sequence = [parse(v["utf8"].encode())["changes"][0] for v in vectors()]
        for x in sequence[:2]:
            m = memory(x["record"], x["expected"])
            self.h.accept(inline([m]))
            self.assertEqual(self.h.heads(self.k), [x["record"]["revision"]])
            self.assertEqual(self.h.rows[self.k, m["rev"]]["body"], x["record"]["content"])
        # The other candidate exists at the producer. Never infer it from the conflict notice.
        self.h.accept(inline([self.c]))
        self.assertEqual(self.h.heads(self.k), sequence[2]["heads"])
        resolution = sequence[3]
        m = memory(resolution["record"], resolution["expected"])
        self.h.accept(inline([m]))
        self.assertEqual(self.h.heads(self.k), ["9"*32])
        self.assertEqual(sorted(p["rev"] for p in m["links"]), resolution["expected"])
        self.h.accept(inline())
        # Withdrawal is not a tombstone. A selection alone leaves the head present.
        self.assertEqual(self.h.heads(self.k), ["9"*32])
        self.h.accept(inline([m], [dict(identifier=self.k)]))
        self.h.accept(inline([self.c]))
        self.assertEqual(self.h.heads(self.k), [])

    def test_revision_tombstone_never_retires_sibling(self):
        self.h.accept(inline([self.b, self.c]))
        self.h.accept(inline([self.a, self.b], [dict(identifier=self.k, rev="7"*32)]))
        self.assertEqual(self.h.heads(self.k), ["8"*32])
        self.assertNotIn((self.k, "7"*32), self.h.rows)

    def test_order_duplicates_and_origin(self):
        for m in (self.b, self.a, self.b):
            self.h.accept(inline([m]))
        self.assertEqual(self.h.heads(self.k), ["7"*32])
        self.assertEqual(len(self.h.rows), 2)
        self.assertRaises(ValueError, self.h.accept, dict(inline(), origin="other"))

    def test_omp_checksum_and_same_revision_equivocation(self):
        self.h.accept(inline([self.a]))
        self.assertRaises(ValueError, self.h.accept, inline([dict(self.b, body="altered")]))
        self.assertRaises(ValueError, self.h.accept, inline([memory(record(6, "edited"), [])]))
        self.assertEqual(self.h.heads(self.k), ["6"*32])

    def test_pam_retraction_and_old_delta(self):
        (base, update, retract), _, _ = documents()
        merged = pam_merge(base, update)
        self.assertEqual(merged["memories"][0]["content"], "Signal green.")
        held = pam_merge(merged, retract)
        self.assertEqual(held["memories"][0]["status"], "retracted")
        self.assertEqual(held["memories"][0]["content"], "Signal green.")
        self.assertRaises(ValueError, pam_merge, base, dict(update, base_export_id="wrong"))
        # Deliberate negative control. Base matching + ID overwrite alone restores active.
        self.assertEqual(pam_merge(held, update)["memories"][0]["status"], "active")

    def test_macpaw_tombstone_precedes_rows_and_blocks_replay(self):
        _, resource, tomb = documents()
        retired = set()
        self.assertEqual(mac_import([resource], [], retired), [resource])
        self.assertEqual(mac_import([resource], [tomb], retired), [])
        self.assertEqual(mac_import([resource], [], retired), [])

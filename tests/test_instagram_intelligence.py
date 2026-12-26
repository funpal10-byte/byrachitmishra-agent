import datetime as dt
import tempfile
import unittest
from pathlib import Path
from agent.instagram_intelligence import load_plan,build_pack,write_pack,ROOT

class InstagramIntelligenceTests(unittest.TestCase):
    def test_calendar(self):
        p=load_plan()
        pack=build_pack(p,dt.date(2026,12,28))
        self.assertEqual(len(pack["posts"]),13)
        self.assertEqual(pack["end"],"2027-01-26")
        self.assertEqual({f:sum(x["format"]==f for x in pack["posts"]) for f in ("reel","carousel","photo_essay")},{"reel":8,"carousel":4,"photo_essay":1})
        self.assertTrue(all(not x["publish_eligible"] for x in pack["posts"]))
    def test_pack(self):
        with tempfile.TemporaryDirectory() as d:
            out=write_pack(build_pack(load_plan(),dt.date(2026,12,28)),d)
            self.assertTrue((out/"REVIEW.md").is_file())
            self.assertTrue((out/"review_pack.json").is_file())
    def test_publishing_tree_rejected(self):
        with self.assertRaises(ValueError):
            write_pack(build_pack(load_plan(),dt.date(2026,12,28)),ROOT/"content"/"queue")

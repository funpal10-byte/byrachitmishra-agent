import datetime as dt
import tempfile
import unittest
from pathlib import Path
from agent.instagram_intelligence import load_plan,build_pack,write_pack,ROOT

class InstagramIntelligenceTests(unittest.TestCase):
    def test_calendar(self):
        p=load_plan()
        start=dt.date.fromisoformat(p['start'])
        pack=build_pack(p,start)
        self.assertEqual(len(pack["posts"]),13)
        self.assertEqual(pack["end"],(start+dt.timedelta(days=p["days"]-1)).isoformat())
        self.assertEqual(len({x["date"] for x in pack["posts"]}),13)
        self.assertTrue(all(not x["publish_eligible"] for x in pack["posts"]))
    def test_pack(self):
        with tempfile.TemporaryDirectory() as d:
            out=write_pack(build_pack(load_plan(),dt.date(2026,12,28)),d)
            self.assertTrue((out/"REVIEW.md").is_file())
            self.assertTrue((out/"review_pack.json").is_file())
    def test_publishing_tree_rejected(self):
        with self.assertRaises(ValueError):
            write_pack(build_pack(load_plan(),dt.date(2026,12,28)),ROOT/"content"/"queue")

    def test_creative_routes(self):
        from agent.creative_director import choose_creative
        plan=load_plan(ROOT/"editorial/archive/2026-12-28/instagram_plan.json")
        ideas={i["id"]:i for i in plan["ideas"]}
        p=choose_creative(ideas[1])
        self.assertEqual(p["treatment"],"product_3d")
        self.assertFalse(p["character"])
        self.assertFalse(p["offline_ready"])
        self.assertTrue(choose_creative(ideas[27])["character"])
        self.assertTrue(choose_creative(ideas[4])["offline_ready"])
        self.assertEqual(choose_creative(ideas[5])["treatment"],"owner_photography")
        self.assertFalse(choose_creative({"format":"reel"})["offline_ready"])
        self.assertGreater(len({choose_creative(x)["treatment"] for x in ideas.values()}),5)
        bad={**ideas[27],"creative_direction":{**ideas[27]["creative_direction"],"character_action":""}}
        with self.assertRaises(ValueError):
            choose_creative(bad)
        pack=build_pack(plan,dt.date(2026,12,28))
        self.assertEqual(sum(pack["creative_mix"].values()),13)
        self.assertTrue(all("creative_decision" in p for p in pack["posts"]))
        self.assertEqual(next(p for p in pack["posts"] if p["id"]==27)["creative_decision"]["treatment"],"hybrid")
        self.assertEqual(next(p for p in pack["posts"] if p["id"]==24)["creative_decision"]["treatment"],"animated_infographic")


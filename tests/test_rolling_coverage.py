import datetime as dt
import tempfile, unittest, json, hashlib
from pathlib import Path
from agent.instagram_intelligence import load_plan, ROOT
from agent.rolling_coverage import audit

class CoverageTests(unittest.TestCase):
    def test_current_cycle_rollover(self):
        p=load_plan(ROOT/"editorial/archive/2026-12-28/instagram_plan.json")
        with tempfile.TemporaryDirectory() as d:
            result=audit(p,dt.date(2027,1,10),Path(d))
            self.assertTrue(result["next_cycle_required"])
            self.assertEqual(result["next_cycle_start"],"2027-01-27")
            self.assertTrue(all(x["state"]=="vacant" for x in result["slots"]))
    def test_manifest_ready_not_approved_and_collision(self):
        p=load_plan(ROOT/"editorial/archive/2026-12-28/instagram_plan.json")
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);f=root/"editorial/production/test";f.mkdir(parents=True)
            post={"rm_monthly":True,"rm_id":1,"scheduled_for":"2026-12-28T20:00:00+05:30",
                  "format":"reel","images":["cover.jpg"],"video":"reel.mp4"}
            (f/"post.json").write_text(json.dumps(post));(f/"cover.jpg").write_bytes(b"cover");(f/"reel.mp4").write_bytes(b"video")
            (f/"review_manifest.json").write_text(json.dumps({"review_required":True,"files":{n:hashlib.sha256((f/n).read_bytes()).hexdigest() for n in ("post.json","cover.jpg","reel.mp4")}}))
            result=audit(p,dt.date(2026,12,28),root,1)
            self.assertEqual(result["slots"][0]["state"],"review_ready")
            (f/"reel.mp4").write_bytes(b"tampered")
            self.assertEqual(audit(p,dt.date(2026,12,28),root,1)["slots"][0]["state"],"invalid_staged")
            g=root/"content/queue/other";g.mkdir(parents=True);(g/"post.json").write_text(json.dumps({"scheduled_for":post["scheduled_for"]}))
            self.assertTrue(audit(p,dt.date(2026,12,28),root,1)["slots"][0]["collisions"])

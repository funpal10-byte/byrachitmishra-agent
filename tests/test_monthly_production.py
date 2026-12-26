import unittest,datetime as dt
from unittest.mock import patch
from agent.monthly_production import plan_work,make_post,IST,read,COPY
from agent.schema import validate,check_voice
from agent.config import load_brand
from agent.instagram_intelligence import load_plan,ROOT,build_pack

def before_cycle():
    return dt.datetime.combine(dt.date.fromisoformat(load_plan()["start"])-dt.timedelta(days=1),dt.time(),IST)
class MonthlyProductionTests(unittest.TestCase):
    @patch("agent.monthly_production.existing_ids",return_value=set())
    def test_calendar_and_holds(self,_):
        rows=list(plan_work(before_cycle(),True))
        self.assertEqual(len(rows),13)
        self.assertTrue(all(isinstance(s.get('blocked',''),str) for _,s in rows))
        self.assertEqual(set(read(COPY)),{str(s['id']) for s in load_plan()['calendar']})
    @patch("agent.monthly_production.existing_ids",return_value=set())
    def test_ready_posts_validate(self,_):
        for i,s in plan_work(before_cycle(),True):
            if s.get('blocked'):continue
            p=make_post(i,s);self.assertFalse(validate(p),p['title']);self.assertFalse(check_voice(p,load_brand().voice.get('banned_phrases',[])))
            self.assertEqual(p['status'],'draft');self.assertTrue(p['scheduled_for'].endswith('+05:30'))
            self.assertEqual(p['author'],'Rachit Mishra')
    def test_expired_do_not_regenerate(self):
        self.assertEqual(list(plan_work(dt.datetime.combine(dt.date.fromisoformat(load_plan()["start"])+dt.timedelta(days=load_plan()["days"]),dt.time(),IST),True)),[])

    @patch("agent.monthly_production.existing_ids",return_value=set())
    def test_monthly_creative_routes(self,_):
        from agent.monthly_production import render
        baseline=load_plan(ROOT/"editorial/archive/2026-12-28/instagram_plan.json")
        idea=next(i for i in build_pack(baseline,dt.date.fromisoformat(baseline["start"]))["posts"] if i["id"]==1)
        spec=read(ROOT/"editorial/archive/2026-12-28/monthly_copy.json")["1"]
        p=make_post(idea,spec)
        self.assertEqual(p["rm_creative"]["treatment"],"product_3d")
        self.assertFalse(p["rm_creative"]["character"])
        with self.assertRaisesRegex(ValueError,"Specialist production"):
            render(p,None)


import unittest,datetime as dt
from unittest.mock import patch
from agent.monthly_production import plan_work,make_post,IST,read,COPY
from agent.schema import validate,check_voice
from agent.config import load_brand
from agent.instagram_intelligence import load_plan
class MonthlyProductionTests(unittest.TestCase):
    @patch("agent.monthly_production.existing_ids",return_value=set())
    def test_calendar_and_holds(self,_):
        rows=list(plan_work(dt.datetime(2026,12,26,tzinfo=IST),True))
        self.assertEqual(len(rows),13)
        self.assertEqual({i['id'] for i,s in rows if s.get('blocked')},{2,3,5,12,21})
        self.assertEqual(set(read(COPY)),{str(s['id']) for s in load_plan()['calendar']})
    @patch("agent.monthly_production.existing_ids",return_value=set())
    def test_ready_posts_validate(self,_):
        for i,s in plan_work(dt.datetime(2026,12,26,tzinfo=IST),True):
            if s.get('blocked'):continue
            p=make_post(i,s);self.assertFalse(validate(p),p['title']);self.assertFalse(check_voice(p,load_brand().voice.get('banned_phrases',[])))
            self.assertEqual(p['status'],'draft');self.assertTrue(p['scheduled_for'].endswith('+05:30'))
            self.assertEqual(p['author'],'Rachit Mishra')
    def test_expired_do_not_regenerate(self):
        self.assertEqual(list(plan_work(dt.datetime(2027,2,1,tzinfo=IST),True)),[])

    @patch("agent.monthly_production.existing_ids",return_value=set())
    def test_monthly_creative_routes(self,_):
        from agent.monthly_production import render
        rows=list(plan_work(dt.datetime(2026,12,26,tzinfo=IST),True))
        idea,spec=next((i,s) for i,s in rows if i["id"]==1)
        p=make_post(idea,spec)
        self.assertEqual(p["rm_creative"]["treatment"],"product_3d")
        self.assertFalse(p["rm_creative"]["character"])
        with self.assertRaisesRegex(ValueError,"Specialist production"):
            render(p,None)

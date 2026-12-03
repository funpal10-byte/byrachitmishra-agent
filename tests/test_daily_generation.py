import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from agent import config, daily_generation, run_batch, content_strategy, llm
from tests.test_content_pipeline import article, useful_post


class DailyGenerationTests(unittest.TestCase):
    def test_overdue_posts_cannot_be_offered_as_ready(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            brand = config.load_brand()
            daily = daily_generation.DailyDraft(root, brand, dt.date(2026,12,13))
            daily.plan = {str(i):{} for i in range(10)}
            past = (dt.datetime.now(brand.timezone)-dt.timedelta(days=1)).isoformat()
            for i in range(10):
                target = root/str(i)
                target.mkdir()
                daily_generation.write(target/'post.json', {'scheduled_for':past})
            self.assertFalse(daily.ready())
            self.assertTrue(daily.state['overdue'])
            future = (dt.datetime.now(brand.timezone)+dt.timedelta(days=14)).isoformat()
            for post in root.glob('*/post.json'):
                daily_generation.write(post, {'scheduled_for':future})
            self.assertTrue(daily.ready())
            self.assertNotIn('overdue', daily.state)

    def test_existing_batch_keeps_its_sources_and_decisions(self):
        brand = config.load_brand()
        with tempfile.TemporaryDirectory() as folder:
            from pathlib import Path
            root = Path(folder)
            sources = {f"{s['day']}-{s['time']}":article(i) for i,s in enumerate(brand.slots)}
            decisions = {k:{} for k in sources}
            daily_generation.write(root/'SOURCE_PLAN.json', sources)
            daily_generation.write(root/'DECISION_PLAN.json', decisions)
            with patch('agent.daily_research.select', side_effect=AssertionError('replanned legacy batch')):
                daily = daily_generation.DailyDraft(root, brand, dt.date(2026,12,7))
                self.assertEqual(daily.prepare([]), (sources, decisions))
                self.assertTrue(daily.state['legacy'])

    def test_quiet_week_waits_until_sunday_and_never_opens_under_ten(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            daily = daily_generation.DailyDraft(root, config.load_brand(), dt.date(2026,12,11))
            daily.plan = {str(i):{} for i in range(10)}
            for i in range(10):
                target = root/str(i)
                target.mkdir()
                daily_generation.write(target/'post.json', {'title':str(i)})
            self.assertFalse(daily.ready())
            daily.today = dt.date(2026,12,13)
            self.assertTrue(daily.ready())
            (root/'9'/'post.json').unlink()
            self.assertFalse(daily.ready())

    def test_budget_survives_restart_and_quota_wait_refunds_interruption(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            day = dt.date(2026,12,7)
            budget = daily_generation.DailyDraft(root, config.load_brand(), day)
            self.assertTrue(budget.start())
            budget.quota_wait()
            self.assertEqual(budget.remaining, 2)
            self.assertTrue(budget.start())
            restored = daily_generation.DailyDraft(root, config.load_brand(), day)
            self.assertEqual(restored.remaining, 1)
            self.assertTrue(restored.start())
            self.assertFalse(restored.start())
            next_day = daily_generation.DailyDraft(root, config.load_brand(), day + dt.timedelta(days=1))
            self.assertEqual(next_day.remaining, 2)

    def test_incremental_decisions_cannot_overwrite_reserved_slots(self):
        old = dict(cluster='positioning', key='original_decision', question='Original buying question',
                   tool='Original comparison tool', novelty='Original distinct contribution')
        new = dict(old, key='new_decision_key', cluster='commercial')
        with tempfile.TemporaryDirectory() as folder, \
             patch.object(llm, 'generate', return_value=json.dumps({'old':new,'new':new})):
            with self.assertRaises(ValueError):
                content_strategy.decision_plan(Path(folder), {'new':article(0)}, [], reserved={'old':old})

    def test_seven_daily_runs_make_fifteen_posts_without_premature_approval(self):
        real_datetime = dt.datetime
        clock = {'day':dt.date(2026,12,7)}
        class FixedDatetime(real_datetime):
            @classmethod
            def now(cls, tz=None):
                return cls.combine(clock['day'], dt.time(6), tzinfo=tz)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            queue = root/'queue'
            queue.mkdir()
            calls = []
            music_indices = []
            first = {'quota':True}
            def draft(*args, **kwargs):
                calls.append(clock['day'])
                if first['quota']:
                    first['quota'] = False
                    raise llm.QuotaDeferred('wait for reset')
                p = useful_post()
                p.update(title=f'post {len(calls)}', format=args[3], pillar=args[2].id)
                return p
            def news(*args):
                return [dict(article(i+10), source='recent_development', research_angle={
                    'event_date':clock['day'].isoformat(), 'event_key':f'event-{i}'}) for i in range(10)]
            def images(post, brand, target, **kwargs):
                p = target/'image.jpg'
                p.write_bytes(b'fixture')
                return [p]
            def video(post, brand, target, **kwargs):
                music_indices.append(kwargs['index'])
                (target/'reel.mp4').write_bytes(b'fixture')
                return True
            output = root/'output'
            with patch.multiple(config, ROOT=root, QUEUE_DIR=queue, APPROVED_DIR=root/'approved', PUBLISHED_DIR=root/'published'), \
                 patch.object(config, 'api_key', return_value='test'), \
                 patch('agent.run_batch.dt.datetime', FixedDatetime), \
                 patch('agent.blog_pool.available_articles', return_value=[article(i) for i in range(10)]), \
                 patch('agent.daily_research.select', side_effect=news), \
                 patch('agent.content_strategy.decision_plan', side_effect=lambda f,p,h,**kw:{k:{} for k in p}), \
                 patch('agent.generate.generate_post', side_effect=draft), \
                 patch('agent.media_review.review_media', return_value={'approved':True}), \
                 patch.object(run_batch.render, 'render_carousel', side_effect=images), \
                 patch.object(run_batch.render, 'render_reel_cover', side_effect=lambda p,b,t:images(p,b,t)[0]), \
                 patch.object(run_batch.video, 'build_reel', side_effect=video), \
                 patch.object(run_batch.sources, 'preflight', return_value={}), \
                 patch.object(run_batch, 'validate', return_value=[]), \
                 patch.object(run_batch, 'check_voice', return_value=[]), \
                 patch.dict('os.environ', {'DAILY_GENERATION':'true','BATCH_WEEK_START':'2026-12-14','GITHUB_OUTPUT':str(output)}):
                self.assertEqual(run_batch.main(), 0)
                self.assertIn('paused=true', output.read_text())
                for day in range(7):
                    clock['day'] = dt.date(2026,12,7) + dt.timedelta(days=day)
                    output.write_text('')
                    self.assertEqual(run_batch.main(), 0)
                    expected = min(15, 2*(day+1) + (1 if day == 6 else 0))
                    self.assertEqual(len(list(queue.rglob('post.json'))), expected)
                    self.assertIn(f'ready={str(day == 6).lower()}', output.read_text())
                    before = len(calls)
                    self.assertEqual(run_batch.main(), 0)
                    self.assertEqual(len(calls), before)
                posts = [json.loads(p.read_text()) for p in queue.rglob('post.json')]
                self.assertEqual(len({p['source_url'] for p in posts}), 15)
                self.assertEqual(sum(p['source'] == 'blog' for p in posts), 5)
                self.assertEqual(music_indices, [0,1,2,3,4,5,6])

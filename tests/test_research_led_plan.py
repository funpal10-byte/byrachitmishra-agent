import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from agent import blog_pool, config, daily_research as research, editorial, llm
from tests.test_content_pipeline import article


class ResearchLedPlanTests(unittest.TestCase):
    def test_research_gets_topic_priority_over_blog_candidates(self):
        brand = config.load_brand()
        blogs = [article(i) for i in range(10)]
        blogs[0]['title'] = 'Measurement old method'
        blogs[1]['title'] = 'Measurement old budget'
        news = [dict(article(i+10), title=f'Measurement launch {i}', source='recent_development',
                     research_angle={'event_date':'2026-12-09'}) for i in range(2)]
        with tempfile.TemporaryDirectory() as folder:
            batch = Path(folder)/'2026-12-14'
            batch.mkdir()
            with patch.object(blog_pool, 'available_articles', return_value=blogs), \
                 patch.object(research, 'select', return_value=news):
                plan = blog_pool.week_plan(batch, brand.slots, brand.pillars, [])
            self.assertEqual(sum(a.get('source') == 'recent_development' for a in plan.values()), 2)
            self.assertFalse(any(a['title'].startswith('Measurement old') for a in plan.values()))

    def test_research_does_not_go_stale_in_late_week_slots(self):
        brand = config.load_brand()
        news = [dict(article(i+10), source='recent_development',
                     research_angle={'event_date':'2026-12-01'}) for i in range(7)]
        with tempfile.TemporaryDirectory() as folder:
            batch = Path(folder)/'2026-12-14'
            batch.mkdir()
            with patch.object(blog_pool, 'available_articles', return_value=[article(i) for i in range(10)]), \
                 patch.object(research, 'select', return_value=news):
                plan = blog_pool.week_plan(batch, brand.slots, brand.pillars, [])
            self.assertEqual(len(plan), 10)
            self.assertEqual(sum(a.get('source') == 'recent_development' for a in plan.values()), 2)

    def test_rejected_cached_selection_can_be_refreshed(self):
        import os
        from unittest.mock import Mock
        backend = Mock(side_effect=['bad output', 'fresh output'])
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'LLM_CACHE_DIR':folder}), \
             patch.object(config, 'provider', return_value='gemini'), patch.object(config, 'api_key', return_value='set'), \
             patch.dict(llm._BACKENDS, {'gemini':backend}):
            messages = [{'role':'user','content':'Select research'}]
            self.assertEqual(llm.generate('system', messages), 'bad output')
            self.assertEqual(llm.generate('system', messages), 'bad output')
            llm.invalidate_response('system', messages)
            self.assertEqual(llm.generate('system', messages), 'fresh output')
            self.assertEqual(backend.call_count, 2)

    def test_seven_strong_developments_make_twelve_posts_and_keep_five_blogs(self):
        brand = config.load_brand()
        brand.raw['schedule']['weekly_max'] = 15
        news = [dict(article(i+10), source='recent_development', research_angle={}) for i in range(7)]
        with tempfile.TemporaryDirectory() as folder:
            batch = Path(folder)/'2026-12-14'
            batch.mkdir()
            with patch.object(config, 'load_brand', return_value=brand), \
                 patch.object(blog_pool, 'available_articles', return_value=[article(i) for i in range(10)]), \
                 patch.object(research, 'select', return_value=news):
                plan = blog_pool.week_plan(batch, brand.slots, brand.pillars, [])
            self.assertEqual(len(plan), 12)
            self.assertEqual(sum(a.get('source') != 'recent_development' for a in plan.values()), 5)
            with patch.object(research, 'select', side_effect=AssertionError('Changed saved plan')):
                self.assertEqual(blog_pool.week_plan(batch, brand.slots, brand.pillars, []), plan)

    def test_legacy_ten_post_plan_is_not_expanded_on_retry(self):
        brand = config.load_brand()
        plan = {f"{s['day']}-{s['time']}":article(i) for i,s in enumerate(brand.slots)}
        with tempfile.TemporaryDirectory() as folder:
            batch = Path(folder)
            (batch/'SOURCE_PLAN.json').write_text(json.dumps(plan))
            with patch.object(research, 'select', side_effect=AssertionError('legacy reshuffle')):
                self.assertEqual(blog_pool.week_plan(batch, brand.slots, brand.pillars, []), plan)

    def test_quota_wait_does_not_freeze_blog_only_plan(self):
        brand = config.load_brand()
        with tempfile.TemporaryDirectory() as folder:
            batch = Path(folder)/'2026-12-14'
            batch.mkdir()
            with patch.object(blog_pool, 'available_articles', return_value=[article(i) for i in range(10)]), \
                 patch.object(research, 'select', side_effect=llm.QuotaDeferred('wait')):
                with self.assertRaises(llm.QuotaDeferred):
                    blog_pool.week_plan(batch, brand.slots, brand.pillars, [])
            self.assertFalse((batch/'SOURCE_PLAN.json').exists())

    def test_same_event_across_publishers_and_history_is_not_selected_twice(self):
        body = 'On November 18, 2026, the company published its new industrial brand architecture.'
        rows = [dict(article(i), body=body, link=f'https://publisher{i}.com/event') for i in range(2)]
        item = dict(index=0, event_date='2026-11-18', event_evidence=body,
                    event_key='industrial_architecture_launch', kind='case_study', theme='b2b_brand',
                    angle='Our view: clarify the buying decision.', tool='Compare two buyer paths.',
                    why_it_matters='Buyers need a clear ownership boundary.',
                    tradeoff='Recognition versus portfolio consistency.', caveat='Sales impact was not measured.')
        with patch.object(research, 'recent_candidates', return_value=rows), \
             patch.object(llm, 'generate', return_value=json.dumps({'selected':[item, dict(item,index=1)]})):
            self.assertEqual(len(research.select(dt.date(2026,11,23), [], config.load_brand())), 1)
            history = [editorial.snapshot({'research_angle':item})]
            self.assertEqual(research.select(dt.date(2026,11,23), history, config.load_brand()), [])

    def test_research_quota_pause_propagates(self):
        with patch.object(research, 'recent_candidates', return_value=[article(0)]), \
             patch.object(llm, 'generate', side_effect=llm.QuotaDeferred('wait')):
            with self.assertRaises(llm.QuotaDeferred):
                research.select(dt.date(2026,12,14), [], config.load_brand())

    def test_future_batch_uses_available_last_week_not_future_dates(self):
        today = dt.datetime.now(config.load_brand().timezone).date()
        start, end = research.research_window(today + dt.timedelta(days=20))
        self.assertEqual(end, today)
        self.assertEqual(start, today - dt.timedelta(days=6))

    def test_article_body_excludes_menu_and_related_links(self):
        html = '<nav>Misleading menu</nav><article><p>Actual documented event.</p><aside>Unrelated scandal</aside></article>'
        self.assertEqual(research.article_text(html), 'Actual documented event.')

    def test_atom_feed_is_supported(self):
        xml = '<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Enterprise launch</title><published>2026-11-18T08:00:00Z</published><link href="https://example.com/event"/></entry></feed>'
        self.assertEqual(len(research.feed_items(xml, dt.date(2026,11,18))), 1)

    def test_fifteen_distinct_slots_stay_in_the_green_theme(self):
        brand = config.load_brand()
        brand.raw['schedule']['weekly_max'] = 15
        slots = brand.slots + brand.optional_slots
        self.assertEqual(len(slots), 15)
        self.assertEqual(len({(s['day'], s['time']) for s in slots}), 15)
        self.assertIn('#006a4e', json.dumps(brand.design).lower())

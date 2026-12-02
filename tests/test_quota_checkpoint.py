import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from agent import llm, editorial, blog_pool, config, content_strategy

class QuotaCheckpointTests(unittest.TestCase):
    def test_source_reuse_prefers_oldest_use_not_newest_article(self):
        a=dict(title='Customer conversation',link='https://example.com/a',published='2026-12-01')
        b=dict(title='Leadership decision',link='https://example.com/b',published='2026-01-01')
        previous=[dict(source_url=a['link'],scheduled_for='2026-12-10T08:00:00'),
                  dict(source_url=b['link'],scheduled_for='2026-09-20T08:00:00')]
        brand=config.load_brand()
        self.assertEqual(blog_pool.plan_articles([a,b],brand.slots[:1],brand.pillars,previous)[0]['link'],b['link'])

    def test_planner_names_missing_slots_in_correction(self):
        errors=content_strategy.plan_problems({'mon-08:30':{}},['mon-08:30','mon-19:00'])
        self.assertIn('mon-19:00',errors[0])

    def test_daily_quota_does_not_trigger_immediate_retry(self):
        self.assertTrue(llm.quota_policy(RuntimeError('GenerateRequestsPerDayPerProject limit: 20'))[0])
        self.assertTrue(llm.quota_policy(RuntimeError('input_tokens_per_minute limit: 0'))[0])

    def test_short_limit_honours_retry_hint(self):
        self.assertEqual(llm.quota_policy(RuntimeError('{"retryDelay":"75s"}')),(False,76))
        self.assertEqual(llm.quota_policy(RuntimeError('Retry in 2s')),(False,60))

    def test_successful_response_resumes_without_provider_call(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{'LLM_CACHE_DIR':d}), \
             patch.object(llm.config,'provider',return_value='gemini'), \
             patch.object(llm.config,'api_key',return_value='set'), \
             patch.dict(llm._BACKENDS,{'gemini':lambda *a:'{"ok":true}'}):
            messages=[{'role':'user','content':'original'}]
            self.assertEqual(llm.generate('system',messages),' {"ok":true}'.strip())
            with patch.dict(llm._BACKENDS,{'gemini':lambda *a:(_ for _ in ()).throw(llm.LLMError('unavailable'))}):
                self.assertEqual(llm.generate('system',messages),'{"ok":true}')
                with self.assertRaises(llm.LLMError):llm.generate('changed prompt',messages)
                with self.assertRaises(llm.LLMError):llm.generate('system',[{'role':'user','content':'changed'}])
                with self.assertRaises(llm.LLMError):llm.generate('system',messages,web_search=1)
            self.assertEqual(len(list(Path(d).glob('*.json'))),1)

    def test_prompt_memory_keeps_every_decision_without_all_slide_bodies(self):
        records=[dict(title=f'Topic {i}',hook=f'Hook {i}',claim=f'Claim {i}',
            reader_decision={'key':f'key-{i}'},visible_takeaway='a'*5000) for i in range(80)]
        compact=editorial.prompt_history(records,'Topic 30')
        self.assertEqual(len(compact),80)
        self.assertEqual({p['reader_decision']['key'] for p in compact},{f'key-{i}' for i in range(80)})
        self.assertLess(len(json.dumps(compact)),len(json.dumps(records))/5)
        self.assertEqual(sum('visible_takeaway' in p for p in compact),6)

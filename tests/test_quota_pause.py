import datetime as dt
import json
import os
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from agent import llm, quota_state, run_batch


class QuotaPauseTests(unittest.TestCase):
    def setUp(self):
        llm._cooldown_until.clear()
        llm._working_variant.clear()

    def tearDown(self):
        llm._cooldown_until.clear()
        llm._working_variant.clear()

    def test_daily_reset_tracks_pacific_daylight_saving(self):
        for day, hour in [('2026-07-01', 7), ('2026-12-01', 8)]:
            now = dt.datetime.fromisoformat(day + 'T12:00:00+00:00').timestamp()
            reset = dt.datetime.fromtimestamp(quota_state.reset_at(now), dt.timezone.utc)
            self.assertEqual((reset.hour, reset.minute), (hour, 1))
            self.assertEqual(reset.day, 2)

    def test_process_restart_skips_provider_until_reset_then_resumes(self):
        from google import genai
        client = Mock()
        exhausted = RuntimeError('429 GenerateRequestsPerDayPerProject limit: 20')
        exhausted.code = 429
        client.models.generate_content.side_effect = exhausted
        now = dt.datetime(2026, 12, 2, 12, tzinfo=dt.timezone.utc).timestamp()
        with tempfile.TemporaryDirectory() as folder, \
             patch.dict(os.environ, {'LLM_CACHE_DIR': folder}), \
             patch.object(genai, 'Client', return_value=client), \
             patch.object(llm, '_gemini_candidates', return_value=['test-model']), \
             patch.object(llm, '_pace'), patch.object(llm.time, 'time', return_value=now):
            with self.assertRaises(llm.QuotaDeferred):
                llm._gemini_generate('system', [{'role':'user','content':'draft'}], 100)
            self.assertEqual(client.models.generate_content.call_count, 1)
            reset = quota_state.read()['test-model']
            llm._cooldown_until.clear()  # Fresh runner/process.
            with self.assertRaises(llm.QuotaDeferred):
                llm._gemini_generate('system', [{'role':'user','content':'draft'}], 100)
            self.assertEqual(client.models.generate_content.call_count, 1)
            llm._cooldown_until.clear()
            client.models.generate_content.side_effect = None
            client.models.generate_content.return_value = types.SimpleNamespace(text='{"ok":true}', candidates=[])
            with patch.object(llm.time, 'time', return_value=reset + 1):
                self.assertEqual(llm._gemini_generate('system', [{'role':'user','content':'draft'}], 100), '{"ok":true}')
            self.assertEqual(client.models.generate_content.call_count, 2)

    def test_wait_file_does_not_trust_corrupt_or_unbounded_timestamps(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'LLM_CACHE_DIR':folder}):
            quota_state.path().write_text('{broken')
            self.assertEqual(quota_state.read(), {})
            quota_state.save({'bad': float('inf'), 'expired': 0})
            self.assertEqual(quota_state.read(), {})

    def test_pause_never_emits_a_partial_batch_count(self):
        with tempfile.TemporaryDirectory() as folder:
            output, summary = Path(folder)/'output', Path(folder)/'summary'
            with patch.dict(os.environ, {'GITHUB_OUTPUT':str(output), 'GITHUB_STEP_SUMMARY':str(summary)}):
                self.assertEqual(run_batch.pause_for_quota(llm.QuotaDeferred('waiting')), 0)
            self.assertEqual(output.read_text(), 'paused=true\n')
            self.assertIn('No partial approval PR', summary.read_text())

    def test_repeated_quality_error_cannot_replay_identical_cached_requests_forever(self):
        with tempfile.TemporaryDirectory() as folder:
            repair = Path(folder)/'REPAIR.txt'
            run_batch.save_repair(repair, 'Model returned invalid JSON')
            first = repair.read_text()
            run_batch.save_repair(repair, 'Model returned invalid JSON')
            self.assertNotEqual(first, repair.read_text())
            self.assertIn('Repair revision: 2', repair.read_text())
            self.assertIn('Model returned invalid JSON', repair.read_text())

import datetime as dt
import tempfile
import unittest
from pathlib import Path
from agent import content_strategy, metrics, schema, video
from tests.test_schema import reel_post


class FirstFrameExperimentTests(unittest.TestCase):
    def test_three_beat_reel_is_readable_and_legacy_rule_still_applies(self):
        post = reel_post()
        hook = post['hook']
        post['reel_script'] = [
            {'onscreen': hook, 'voiceover': hook, 'timecode': '0:00-0:04'},
            {'onscreen': 'Check the record', 'timecode': '0:04-0:09', 'visual': {
                'kind': 'checklist', 'note': 'Example', 'items': [
                    {'label': 'Owner', 'detail': 'Name the approver'},
                    {'label': 'Scope', 'detail': 'Record the limits'}]}},
            {'onscreen': 'Confirm the decision', 'timecode': '0:09-0:12'},
        ]
        self.assertTrue(any('6-10' in e for e in schema.validate(post)))
        post['reel_variant'] = 'first_frame_test'
        self.assertEqual(schema.validate(post), [])
        self.assertEqual(sum(video.beat_durations(post['reel_script'], readable=True)), 13)

    def test_carousel_payoff_must_be_on_slide_two(self):
        source = {'body': 'Check the order before confirming the date.', 'link': 'https://example.com/'}
        step = 'Check the order before confirming the date.'
        post = dict(format='carousel', content_version=4, early_payoff=True, hook='Check the promise',
                    hook_candidates=['Check the promise', 'A promise needs proof', 'Write the terms'],
                    hook_reason='The hook leads to a concrete next step.',
                    useful_takeaway={'visible_steps': [step]},
                    slides=[{'headline':'Check the promise'}, {'headline':'Background'}, {'body':step}],
                    claim_support=[dict(claim=step, source_excerpt=step, source_url=source['link'],
                                        scope='Proposed instruction for a verified order.', basis='proposed_advice')])
        self.assertTrue(any('slide two' in problem for problem in content_strategy.evidence_problems(post, source)))
        post['slides'][1]['body'] = step
        self.assertEqual(content_strategy.evidence_problems(post, source), [])

    def test_snapshots_use_actual_age_and_keep_first_read(self):
        posted = dt.datetime(2026, 12, 21, tzinfo=dt.timezone.utc)
        row = {'id':'test', 'posted':posted.isoformat(), 'reach':4, 'type':'REELS',
               'experiment':{'duration_seconds':16, 'reel_variant':'first_frame_test'}, 'avg_watch_time':4200}
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            def at(hours, reach):
                return metrics.save_observations({'fetched_at':(posted+dt.timedelta(hours=hours)).isoformat(),
                                                  'posts':[dict(row, reach=reach)]}, folder)
            self.assertEqual(at(23, 2), [])
            at(24, 4)
            at(29, 8)
            reads = at(168, 13)
            self.assertEqual([(p['measurement_window'], p['age_hours'], p['reach']) for p in reads],
                             [('24h', 24, 4), ('7d', 168, 13)])
            self.assertIn('4.2s / 16s', metrics.age_matched_report(reads))

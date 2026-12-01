import datetime as dt
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from agent import config,publish,run_publish


class PublisherRecoveryTests(unittest.TestCase):
    def run_recovery(self,already_recorded=False,exact=True):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);folder=root/'approved'/'week'/'post';folder.mkdir(parents=True)
            post={'title':'test','format':'carousel','caption':'Same opening\nOriginal body','hashtags':[],
                  'scheduled_for':dt.datetime.now(dt.timezone.utc).isoformat(),'status':'approved'}
            f=folder/'post.json';f.write_text(json.dumps(post))
            published=root/'published'
            if already_recorded:
                old=published/'older'/'original';old.mkdir(parents=True)
                (old/'post.json').write_text(json.dumps({'media_id':'123','published_at':'2026-10-01T10:00:00Z'}))
            media={'id':'123','caption':publish._full_caption(post) if exact else 'Same opening\nDifferent post',
                   'timestamp':'2026-11-29T10:00:00Z'}
            with patch.multiple(config,APPROVED_DIR=root/'approved',PUBLISHED_DIR=published,
                    SKIPPED_DIR=root/'skipped',QUEUE_DIR=root/'queue',PUBLISH_ENABLED=True,IG_USER_ID='test',IG_ACCESS_TOKEN='test'), \
                 patch.object(run_publish,'due_posts',return_value=([f],[])), \
                 patch.object(run_publish,'validate',return_value=[]),patch.object(run_publish,'check_voice',return_value=[]), \
                 patch.object(publish,'recent_captions',return_value={'same opening':[media]}), \
                 patch.object(publish,'publish_carousel') as send:
                self.assertEqual(run_publish.main(),0);send.assert_not_called()
            dest=root/('published' if exact and not already_recorded else 'skipped')/'week'/'post'/'post.json'
            result=json.loads(dest.read_text(encoding='utf-8'))
            if already_recorded:
                self.assertEqual(json.loads((old/'post.json').read_text())['published_at'],'2026-10-01T10:00:00Z')
            return result

    def test_exact_caption_recovers_real_id_and_date(self):
        result=self.run_recovery()
        self.assertEqual(result['media_id'],'123')
        self.assertEqual(result['published_at'],'2026-11-29T10:00:00Z')

    def test_same_opening_is_not_a_fake_publication(self):
        result=self.run_recovery(exact=False)
        self.assertEqual(result['status'],'skipped');self.assertNotIn('published_at',result)

    def test_existing_media_is_not_counted_twice(self):
        result=self.run_recovery(already_recorded=True)
        self.assertEqual(result['status'],'skipped');self.assertNotIn('media_id',result)

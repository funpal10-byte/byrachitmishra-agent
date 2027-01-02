"""Offline regressions for music-bearing carousel release. No real Instagram requests."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image
from agent import carousel_music as cm, media_review, publish

@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'ffmpeg/ffprobe required')
class MusicCarouselTests(unittest.TestCase):
    def test_render_review_publish_and_tamper(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            track=folder/'test-signal.wav'
            # Synthetic signal is solely a test fixture, NOT a publication track.
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i',
                            'sine=frequency=440:duration=2',str(track)],check=True)
            images=['slide-01.jpg','slide-02.jpg']
            for name in images:
                Image.new('RGB',(1080,1350),'#26604a').save(folder/name)
            post={'status':'draft','format':'carousel','images':images,'caption':'Test fixture only'}
            (folder/'post.json').write_text(json.dumps(post))
            with self.assertRaises(ValueError):
                cm.validate_carousel(post,folder)
            cm.prepare(folder,track,'synthetic test signal','test only',seconds=4)
            post=json.loads((folder/'post.json').read_text())
            with self.assertRaisesRegex(ValueError,'listening'):
                cm.validate_carousel(post,folder)
            cm.finalize(folder,'Simulated listening attestation for isolated test only; never publish.')
            post=json.loads((folder/'post.json').read_text())
            names=cm.validate_carousel(post,folder)
            manifest=json.loads((folder/'review_manifest.json').read_text())
            self.assertEqual(set(manifest['files']),{'post.json',*images,*names})
            for name,digest in manifest['files'].items():
                self.assertEqual(hashlib.sha256((folder/name).read_bytes()).hexdigest(),digest)
            post['media_review']={'approved':True,'fingerprint':media_review.fingerprint(post,folder)}
            self.assertTrue(media_review.approval_valid(post,folder))
            calls=[]
            def fake_post(path,params):
                calls.append((path,params))
                return {'id':str(len(calls))}
            with patch.object(publish,'_post',side_effect=fake_post), patch.object(publish,'_wait_ready'), patch.object(publish,'asset_url',side_effect=lambda p:'https://example.invalid/'+p.name):
                self.assertEqual(publish.publish_carousel(post,[folder/n for n in names]),'4')
                self.assertEqual([params.get('media_type') for _,params in calls],['VIDEO','VIDEO','CAROUSEL',None])
                self.assertEqual(calls[2][1]['children'],'1,2')
                self.assertEqual(calls[3][1]['creation_id'],'3')
                with self.assertRaises(publish.PublishError):
                    publish.publish_carousel(post,[folder/n for n in reversed(names)])
                self.assertEqual(len(calls),4)
            with (folder/names[0]).open('ab') as stream:
                stream.write(b'tampered')
            self.assertFalse(media_review.approval_valid(post,folder))

if __name__=='__main__':
    unittest.main()

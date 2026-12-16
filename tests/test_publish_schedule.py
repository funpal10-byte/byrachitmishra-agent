import unittest
from pathlib import Path
from unittest.mock import Mock, patch
import yaml
from agent import config, publish


class PublishScheduleTests(unittest.TestCase):
    def test_publisher_checks_soon_after_every_configured_slot(self):
        workflow=yaml.safe_load((Path(__file__).parents[1]/'.github/workflows/publish.yml').read_text())
        trigger=workflow.get('on',workflow.get(True))
        cron=trigger['schedule'][0]['cron'].split()
        self.assertEqual(cron[1:],['*','*','*','*'])
        checked={int(value) for value in cron[0].split(',')}
        self.assertNotIn(0, checked)
        brand=config.load_brand()
        for slot in brand.slots+brand.optional_slots:
            for time in slot.get('time_candidates',[slot['time']]):
                minute = int(time.split(':')[1])
                self.assertLessEqual(min((check - minute) % 60 for check in checked), 5)

    def test_container_failure_retries_but_publish_failure_does_not(self):
        failure = Mock(status_code=500, text='transient')
        success = Mock(status_code=200)
        success.json.return_value = {'id': '123'}
        with patch.object(publish.requests, 'post', side_effect=[failure, success]) as post, \
                patch.object(publish.time, 'sleep') as sleep:
            self.assertEqual(publish._post('account/media', {}), {'id': '123'})
            self.assertEqual(post.call_count, 2)
            sleep.assert_called_once_with(5)
        with patch.object(publish.requests, 'post', return_value=failure) as post:
            with self.assertRaises(publish.PublishError):
                publish._post('account/media_publish', {})
            self.assertEqual(post.call_count, 1)

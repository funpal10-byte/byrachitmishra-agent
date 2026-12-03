import unittest
from pathlib import Path
import yaml
from agent import config


class PublishScheduleTests(unittest.TestCase):
    def test_publisher_checks_each_configured_slot_minute(self):
        workflow=yaml.safe_load((Path(__file__).parents[1]/'.github/workflows/publish.yml').read_text())
        trigger=workflow.get('on',workflow.get(True))
        cron=trigger['schedule'][0]['cron'].split()
        self.assertEqual(cron[1:],['*','*','*','*'])
        checked={int(value) for value in cron[0].split(',')}
        brand=config.load_brand()
        for slot in brand.slots+brand.optional_slots:
            for time in slot.get('time_candidates',[slot['time']]):
                self.assertIn(int(time.split(':')[1]),checked)

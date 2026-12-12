import copy
import datetime as dt
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from agent import config, daily_generation, generate, experiments


class ReachScheduleTests(unittest.TestCase):
    def test_mix_and_every_possible_same_day_window(self):
        brand = config.load_brand()
        self.assertEqual(Counter(s['format'] for s in brand.slots), {'reel':5, 'carousel':5})
        slots = brand.slots + brand.optional_slots
        self.assertEqual(Counter(s['format'] for s in slots), {'reel':5, 'carousel':5})
        for i, a in enumerate(slots):
            for b in slots[i+1:]:
                if a['day'] != b['day']:
                    continue
                for x in a.get('time_candidates', [a['time']]):
                    for y in b.get('time_candidates', [b['time']]):
                        minutes = lambda t: int(t[:2])*60 + int(t[3:])
                        self.assertGreaterEqual(abs(minutes(x)-minutes(y)), 180)

    def test_saved_schedule_survives_configuration_change(self):
        brand = config.load_brand()
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            day = dt.date(2026,12,7)
            saved = daily_generation.DailyDraft(root, brand, day)
            expected = copy.deepcopy(saved.brand.raw['schedule'])
            brand.raw['schedule']['optional_slots'][2]['format'] = 'carousel'
            brand.raw['schedule']['slots'][0]['time'] = '04:00'
            resumed = daily_generation.DailyDraft(root, brand, day)
            self.assertEqual(resumed.brand.raw['schedule'], expected)
            for slot in resumed.brand.slots + resumed.brand.optional_slots:
                self.assertEqual(experiments.choose_slot_time(slot, day),
                                 experiments.choose_slot_time(slot, day+dt.timedelta(days=2)))

    def test_legacy_optional_slots_keep_old_format_and_time(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            plan = {f"{s['day']}-{s['time']}": {} for s in config.load_brand().slots}
            daily_generation.write(root/'SOURCE_PLAN.json', {**plan, 'sat-19:00': {}})
            saved = daily_generation.DailyDraft(root, config.load_brand(), dt.date(2026,12,7))
            self.assertEqual(len(saved.brand.optional_slots), 5)
            self.assertTrue(all(s['format']=='carousel' and 'time_candidates' not in s
                                for s in saved.brand.optional_slots))

    def test_tag_cleanup_keeps_caption_and_specific_tags(self):
        post = {'caption':'A useful original caption.',
                'hashtags':['B2BMarketing','#b2bmarketing','#FYP','#BrandStrategy','#viral']}
        clean = generate._normalise_attribution(post, None)
        self.assertEqual(clean['caption'], 'A useful original caption.')
        self.assertEqual(clean['hashtags'], ['#B2BMarketing','#BrandStrategy'])

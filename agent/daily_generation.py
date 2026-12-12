"""Daily drafting budget and incremental source/decision checkpoints."""
import datetime as dt
import hashlib
import json
import copy
from collections import Counter
from . import blog_pool, content_strategy, daily_research
from .wordpress import canonical_url


def read(path, default):
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else default


def write(path, value):
    pending = path.with_suffix('.tmp')
    pending.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    pending.replace(path)


class DailyDraft:
    def __init__(self, folder, brand, today):
        self.folder, self.brand, self.today = folder, brand, today
        self.path = folder/'DAILY_GENERATION.json'
        self.state = read(self.path, {'version':1, 'days':{},
            'legacy': (folder/'SOURCE_PLAN.json').exists()})
        schedule = copy.deepcopy(brand.raw['schedule'])
        if 'schedule' not in self.state:
            if (folder/'SOURCE_PLAN.json').exists():
                # Migrate checkpoints created before schedule snapshots existed.
                if len(read(folder/'SOURCE_PLAN.json', {})) > len(brand.slots):
                    schedule['weekly_max'] = 15
                for slot in schedule.get('optional_slots', []):
                    slot.pop('time_candidates', None)
                    slot['format'] = 'carousel'
            self.state['schedule'] = schedule
        self.brand = copy.deepcopy(brand)
        self.brand.raw['schedule'] = copy.deepcopy(self.state['schedule'])
        self.day = self.state['days'].setdefault(today.isoformat(), {'attempts':0})
        self.limit = 3 if today.weekday() == 6 else 2
        self.plan = read(folder/'SOURCE_PLAN.json', {})
        self.decisions = read(folder/'DECISION_PLAN.json', {})
        write(self.path, self.state)

    @property
    def remaining(self):
        return max(0, self.limit - self.day['attempts'])

    def start(self):
        if not self.remaining:
            return False
        self.day['attempts'] += 1
        write(self.path, self.state)
        return True

    def quota_wait(self):
        # The interrupted request is checkpointed, and may resume after reset
        # on the same day without forfeiting a daily drafting slot.
        self.day['attempts'] = max(0, self.day['attempts'] - 1)
        write(self.path, self.state)

    def completed(self):
        return [json.loads(p.read_text(encoding='utf-8')) for p in self.folder.glob('*/post.json')]

    def prepare(self, previous):
        completed = self.completed()
        pending = len(self.plan) - len(completed)
        capacity = max(0, self.remaining - pending)
        if capacity and not self.state['legacy'] and not self.state.get('ready'):
            monday = dt.date.fromisoformat(self.folder.name)
            slots = self.brand.slots + self.brand.optional_slots
            unassigned = [s for s in slots if f"{s['day']}-{s['time']}" not in self.plan]
            history = previous + [dict(title=a['title'], source_url=a['link'],
                research_angle=a.get('research_angle', {})) for a in self.plan.values()]
            # Only five base slots and the five optional slots use current news.
            news_keys = {f"{s['day']}-{s['time']}" for s in self.brand.slots[:5] + self.brand.optional_slots}
            need_news = any(f"{s['day']}-{s['time']}" in news_keys for s in unassigned[:capacity])
            news = daily_research.select(monday, history, self.brand) if need_news else []
            blogs = None
            counts = Counter(content_strategy.topic_cluster(a) for a in self.plan.values())
            for slot in unassigned:
                if not capacity or len(self.plan) >= len(slots):
                    break
                key = f"{slot['day']}-{slot['time']}"
                chosen = None
                publication = monday + dt.timedelta(days=('mon','tue','wed','thu','fri','sat','sun').index(slot['day']))
                if key in news_keys:
                    for candidate in news:
                        event_date = dt.date.fromisoformat(candidate['research_angle']['event_date'])
                        if (0 <= (publication-event_date).days <= 14
                                and counts[content_strategy.topic_cluster(candidate)] < 2
                                and canonical_url(candidate['link']) not in {canonical_url(a['link']) for a in self.plan.values()}):
                            chosen = candidate
                            news.remove(candidate)
                            break
                if chosen is None:
                    if slot in self.brand.optional_slots:
                        continue  # An extra slot is earned, never filled with weak news.
                    if blogs is None:
                        blogs = blog_pool.available_articles()
                    chosen = blog_pool.plan_articles(blogs, [slot], self.brand.pillars, history,
                                                     reserved=list(self.plan.values()))[0]
                self.plan[key] = chosen
                counts[content_strategy.topic_cluster(chosen)] += 1
                capacity -= 1
            write(self.folder/'SOURCE_PLAN.json', self.plan)
        missing = {k:a for k,a in self.plan.items() if k not in self.decisions}
        if missing and self.remaining:
            digest = hashlib.sha256(json.dumps(missing, sort_keys=True).encode()).hexdigest()[:16]
            work = self.folder/'.llm-cache'/'decisions'/digest
            work.mkdir(parents=True, exist_ok=True)
            reserved_history = previous + [{'reader_decision':d} for d in self.decisions.values()]
            additions = content_strategy.decision_plan(work, missing, reserved_history, reserved=self.decisions)
            self.decisions.update(additions)
            write(self.folder/'DECISION_PLAN.json', self.decisions)
        return self.plan, self.decisions

    def ready(self):
        posts = self.completed()
        count = len(posts)
        now = dt.datetime.now(self.brand.timezone)
        if any(p.get('scheduled_for') and dt.datetime.fromisoformat(p['scheduled_for']) <= now for p in posts):
            self.state['overdue'] = True
            write(self.path, self.state)
            return False
        self.state.pop('overdue', None)
        ready = (10 <= count <= 15 and count == len(self.plan)
                 and (self.state.get('ready') or self.state['legacy'] or self.today.weekday() == 6 or count == 15))
        if ready:
            self.state['ready'] = True
            write(self.path, self.state)
        return ready

"""Persist provider waits in the same private checkpoint as successful calls."""
import datetime as dt
import json
import os
import time
from pathlib import Path
from zoneinfo import ZoneInfo


def reset_at(now: float) -> float:
    """Google daily quotas reset at midnight Pacific, including DST."""
    local = dt.datetime.fromtimestamp(now, ZoneInfo('America/Los_Angeles'))
    tomorrow = local.date() + dt.timedelta(days=1)
    return dt.datetime.combine(tomorrow, dt.time(), local.tzinfo).timestamp() + 60


def path():
    root = os.getenv('LLM_CACHE_DIR')
    return Path(root) / 'google-quota-state.json' if root else None


def read():
    file = path()
    if file and file.exists():
        try:
            data = json.loads(file.read_text(encoding='utf-8'))
            if not isinstance(data, dict):
                return {}
            waits = data.get('waits', {})
            if isinstance(waits, dict):
                return {k: float(v) for k, v in waits.items()
                        if isinstance(k, str) and isinstance(v, (int, float))
                        and time.time() < v <= time.time() + 90000}
        except (ValueError, OSError, TypeError):
            pass
    return {}


def save(waits):
    file = path()
    if file:
        file.parent.mkdir(parents=True, exist_ok=True)
        pending = file.with_suffix('.tmp')
        pending.write_text(json.dumps({'waits': waits}), encoding='utf-8')
        pending.replace(file)

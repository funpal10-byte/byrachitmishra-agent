"""
The feedback loop. Without this the agent generates every week with no idea
what happened to anything it published.

Pulls per-post insights from the Instagram Graph API into state/metrics.json,
writes a human-readable state/METRICS.md, and exposes brief_context() so the
generator can be told what worked.

    python -m agent.metrics              # fetch and write
    python -m agent.metrics --dry-run    # print, write nothing

Honest note on the numbers, kept in code because it keeps getting forgotten:
at fewer than ~30 posts and ~20 reach each, the differences between posts are
noise. This module reports them anyway, because the baseline has to start
somewhere, but brief_context() deliberately refuses to draw conclusions until
there is enough data to support one.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

from . import experiments

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "state"
JSON_PATH = STATE / "metrics.json"
MD_PATH = STATE / "METRICS.md"
LEDGER_PATH = STATE / "experiments.json"
TIMING_PATH = STATE / "TIMING.md"

# Same `or` pattern as config.py — GitHub passes unset variables as an EMPTY
# STRING, so os.getenv(name, default) returns "" rather than the default.
API_VERSION = os.getenv("IG_API_VERSION") or "v25.0"
BASE = f"https://graph.instagram.com/{API_VERSION}"

# Enough posts before any comparison means anything.
MIN_POSTS_FOR_SIGNAL = 20

# Metric names drift. Ask for the full set, fall back progressively.
METRIC_SETS = [
    ["reach", "saved", "shares", "likes", "comments", "views", "total_interactions"],
    ["reach", "saved", "shares", "likes", "comments"],
    ["reach", "likes", "comments"],
    ["reach"],
]

# These are Reel-only. They are requested separately so a Graph API version
# that does not expose them cannot make us lose the core reach/save/share data.
REEL_METRICS = ("ig_reels_avg_watch_time", "ig_reels_video_view_total_time")


def _token() -> str:
    tok = (os.getenv("IG_ACCESS_TOKEN") or "").strip()
    if not tok:
        raise SystemExit("[metrics] IG_ACCESS_TOKEN is not set — cannot fetch")
    return tok


def _get(path: str, params: dict) -> dict:
    params = {**params, "access_token": _token()}
    for attempt in range(3):
        try:
            r = requests.get(f"{BASE}/{path}", params=params, timeout=30)
        except requests.RequestException as exc:
            if attempt == 2:
                raise RuntimeError('Insights network request failed') from None
            print(f"    network error ({type(exc).__name__}); retrying")
            time.sleep(2 * (attempt + 1))
            continue
        if r.status_code == 200:
            return r.json()
        if r.status_code in (429, 500, 502, 503) and attempt < 2:
            time.sleep(5 * (attempt + 1))
            continue
        raise RuntimeError(f"{r.status_code} on {path}: {r.text[:300]}")
    return {}


def recent_media(limit: int = 50) -> list[dict]:
    rows, after, seen = [], None, set()
    while len(rows) < limit:
        params = {
            "fields": "id,caption,media_type,media_product_type,timestamp,permalink",
            "limit": min(50, limit-len(rows)),
        }
        if after:
            params['after'] = after
        data = _get('me/media', params)
        rows.extend(m for m in data.get('data', []) if m.get('id') not in {r.get('id') for r in rows})
        after = data.get('paging', {}).get('cursors', {}).get('after')
        if not data.get('paging', {}).get('next') or not after or after in seen:
            break
        seen.add(after)
    return rows[:limit]


def insights(media_id: str) -> dict:
    """Insights for one post, degrading gracefully as metric names change."""
    for metrics in METRIC_SETS:
        try:
            data = _get(f"{media_id}/insights", {"metric": ",".join(metrics)})
        except RuntimeError as exc:
            if "does not support" in str(exc) or "nonexisting field" in str(exc).lower():
                continue  # try a smaller set
            if '400' in str(exc) and ('metric' in str(exc).lower()) and '190' not in str(exc):
                continue
            raise
        out = {}
        for row in data.get("data", []):
            values = row.get("values") or []
            if values and isinstance(values[0], dict):
                out[row["name"]] = values[0].get("value")
        if out:
            return out
    return {}


def reel_insights(media_id: str) -> dict:
    """Fetch optional retention metrics without breaking older API versions.

    Average watch time is the direct measure of whether the first-frame hook
    earned attention. It is deliberately additive: accounts or API versions
    that do not expose a metric still get the rest of the weekly report.
    """
    out: dict = {}
    for metric in REEL_METRICS:
        try:
            data = _get(f"{media_id}/insights", {"metric": metric})
        except RuntimeError as exc:
            if "does not support" in str(exc) or "nonexisting field" in str(exc).lower() or ('400' in str(exc) and 'metric' in str(exc).lower() and '190' not in str(exc)):
                continue
            raise
        for row in data.get("data", []):
            values = row.get("values") or []
            if values and isinstance(values[0], dict):
                out[row["name"]] = values[0].get("value")
    return out


def feed_conversion(media_id: str) -> dict:
    """Optional, per-media conversion metrics. Unsupported values stay null."""
    try:
        data = _get(f'{media_id}/insights', {'metric': 'profile_visits,follows'})
    except RuntimeError as exc:
        message = str(exc).lower()
        if '400' in message and 'metric' in message and '190' not in message:
            return {}
        raise
    return {row['name']: ((row.get('values') or [{}])[0].get('value')
                         if row.get('values') else (row.get('total_value') or {}).get('value'))
            for row in data.get('data', [])}


def collect(limit: int = 50) -> dict:
    media = recent_media(limit)
    print(f"[metrics] {len(media)} media items")

    rows = []
    for m in media:
        caption = (m.get("caption") or "").strip()
        first_line = caption.split("\n", 1)[0][:120] if caption else "(no caption)"
        stats = insights(m["id"])
        product_type = m.get("media_product_type") or m.get("media_type") or ""
        if "REEL" in product_type.upper():
            stats.update(reel_insights(m["id"]))
        elif product_type == 'FEED':
            stats.update(feed_conversion(m['id']))
        rows.append(
            {
                "id": m["id"],
                "posted": m.get("timestamp"),
                "type": product_type,
                "permalink": m.get("permalink"),
                "hook": first_line,
                **{k: stats.get(k) for k in
                   ("reach", "views", "likes", "comments", "saved", "shares",
                    "total_interactions", "profile_visits", "follows")},
                "avg_watch_time": stats.get("ig_reels_avg_watch_time"),
                "total_watch_time": stats.get("ig_reels_video_view_total_time"),
                "watch_time_unit": "milliseconds",
                "available_metrics": sorted(stats),
                "distribution": "unknown",
            }
        )
        print(f"  {first_line[:60]:<62} reach={stats.get('reach', '-')}")

    rows.sort(key=lambda r: r.get("posted") or "", reverse=True)
    rows = experiments.enrich_rows(rows, ROOT / "content" / "published")
    return {
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "count": len(rows),
        "posts": rows,
        "timing": [],  # computed from same-age observations when persisted
    }


def _num(rows: list[dict], key: str) -> list[int]:
    return [int(r[key]) for r in rows if r.get(key) is not None]


def save_observations(data, folder):
    """Capture first successful observations near 24h/7d, never overwrite them.

    Six-hour collection tolerates delayed Actions by using 24–36h and 168–180h
    windows. Store actual age; missing windows stay missing, not backfilled.
    """
    folder.mkdir(parents=True, exist_ok=True)
    now = datetime.fromisoformat(data['fetched_at'])
    for row in data['posts']:
        try:
            age = (now-datetime.fromisoformat(row['posted'].replace('Z','+00:00'))).total_seconds()/3600
        except (ValueError, TypeError, KeyError):
            continue
        for label, lower in (('24h',24),('7d',168)):
            if lower <= age < lower+12 and row.get('reach') is not None:
                path = folder / f"{row['id']}-{label}.json"
                if not path.exists():
                    path.write_text(json.dumps({**row,'measurement_window':label,'age_hours':round(age,2),
                        'observed_at':data['fetched_at']},indent=2),encoding='utf-8')
    return [json.loads(p.read_text(encoding='utf-8')) for p in sorted(folder.glob('*.json'))]


def summarise(data: dict) -> str:
    rows = data.get("posts", [])
    if not rows:
        return "# Metrics\n\nNo posts returned.\n"

    n = len(rows)
    reach = _num(rows, "reach")
    total_reach = sum(reach)
    avg = total_reach / len(reach) if reach else 0

    # "Sends" is the strongest ranking input Instagram currently has, so it is
    # worth watching even when the absolute numbers are tiny.
    by_sends = sorted(rows, key=lambda r: (r.get("shares") or 0, r.get("saved") or 0),
                      reverse=True)[:5]
    by_reach = sorted(rows, key=lambda r: r.get("reach") or 0, reverse=True)[:5]

    lines = [
        "# Metrics",
        "",
        f"_Fetched {data['fetched_at']}_",
        "",
        f"- Posts fetched: **{n}**; reach available for **{len(reach)}**. Missing metrics are null, not zero.",
        '- Distribution is unknown unless explicitly recorded; do not infer organic growth or follows from views.',
        f"- Total reach: **{total_reach:,}**",
        f"- Mean reach per post: **{avg:.1f}**",
        f"- Best single post: **{max(reach) if reach else 0}**",
        f"- Total saves: **{sum(_num(rows, 'saved')):,}**  ·  "
        f"sends: **{sum(_num(rows, 'shares')):,}**",
        "",
    ]

    if n < MIN_POSTS_FOR_SIGNAL or avg < 25:
        lines += [
            "> **Read this before drawing conclusions.** At this volume and",
            "> reach, the gap between the best and worst post here is noise,",
            "> not reliable evidence of a winning format. Treat this",
            "> file as a baseline being established, not as a verdict on any",
            "> individual post.",
            "",
        ]

    lines += ["## Most sent and saved", ""]
    for r in by_sends:
        lines.append(
            f"- **{r.get('shares', 0)} sends · {r.get('saved', 0)} saves · "
            f"{r.get('reach', 0)} reach** — {r['hook']}"
        )

    lines += ["", "## Widest reach", ""]
    for r in by_reach:
        lines.append(f"- **{r.get('reach', 0)}** — {r['hook']}")

    lines += ["", "## Every post", "",
              "| Posted | Type | Reach | Saves | Sends | Avg watch time (ms) | Hook |",
              "|---|---|---:|---:|---:|---:|---|"]
    for r in rows:
        posted = (r.get("posted") or "")[:10]
        lines.append(
            f"| {posted} | {r.get('type', '')} | {r.get('reach', 0)} | "
            f"{r.get('saved', 0)} | {r.get('shares', 0)} | "
            f"{r.get('avg_watch_time', 0)} | {r['hook'][:70]} |"
        )
    lines += ["", experiments.timing_markdown(data.get("timing", [])).rstrip()]
    return "\n".join(lines) + "\n"


def age_matched_report(observations):
    lines = ['## 24-hour and seven-day snapshots', '',
             'First available reads at 24–36h or 168–180h after actual publication. '
             'Missing samples are absent. A dash means Instagram did not return that metric. '
             'Watch time can exceed duration when a Reel loops.', '',
             '| Window | Age (h) | Post | Format / test | Reach | Saves | Shares | Watch / duration | Profile visits | Follows |',
             '|---|---:|---|---|---:|---:|---:|---|---:|---:|']
    for row in sorted(observations, key=lambda r: r.get('posted') or '', reverse=True)[:100]:
        meta = row.get('experiment') or {}
        variant = (meta.get('reel_variant') if row.get('type') == 'REELS'
                   else 'slide-two payoff' if meta.get('early_payoff') else row.get('type'))
        watch, duration = row.get('avg_watch_time'), meta.get('duration_seconds')
        retention = f'{watch / 1000:.1f}s / {duration:g}s' if watch is not None and duration else '—'
        values = [row.get(k) for k in ('reach', 'saved', 'shares')]
        values += [retention, row.get('profile_visits'), row.get('follows')]
        hook = str(row.get('hook') or '').replace('|', '/')
        cells = [row.get('measurement_window'), row.get('age_hours'), hook, variant, *values]
        lines.append('| ' + ' | '.join(str(v) if v is not None else '—' for v in cells) + ' |')
    if not observations:
        lines += ['', 'No measured posts have reached either window yet.']
    return '\n'.join(lines) + '\n'


def brief_context(max_examples: int = 5) -> str:
    """Report evidence limits without feeding old winning hooks back as templates."""
    if not JSON_PATH.exists():
        return ""
    try:
        rows = json.loads(JSON_PATH.read_text(encoding="utf-8")).get("posts", [])
    except (ValueError, OSError):
        return ""
    if len(rows) < MIN_POSTS_FOR_SIGNAL:
        return ""
    reach = sum(r.get("reach") or 0 for r in rows)
    saves = sum(r.get("saved") or 0 for r in rows)
    sends = sum(r.get("shares") or 0 for r in rows)
    return (
        f"PERFORMANCE CONTEXT: {len(rows)} posts, {reach} total reach, "
        f"{saves} saves, {sends} sends. These totals do not establish a winning "
        "topic or causal effect. Do not copy previous hooks or interpret one "
        "save as a proven formula. Prioritise new source-backed tools and "
        "distinct reader decisions; measure their results over time."
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=50)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    data = collect(args.limit)
    if not args.dry_run:
        observations = save_observations(data, STATE/'observations')
        # Restore schedule metadata for older snapshots in memory. Keep the
        # original measured values and observation files intact.
        schedules, _ = experiments.published_metadata(ROOT / "content" / "published")
        for row in observations:
            match = schedules.get(str(row.get("id") or ""))
            if match and match.get("scheduled_for"):
                row['experiment'] = {**(row.get('experiment') or {}), **match}
        data['timing'] = experiments.timing_recommendations(observations)
    md = summarise(data)
    if not args.dry_run:
        md += '\n' + age_matched_report(observations)

    if args.dry_run:
        print("\n" + md)
        return 0

    STATE.mkdir(parents=True, exist_ok=True)
    JSON_PATH.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    MD_PATH.write_text(md, encoding="utf-8")
    ledger = {
        "fetched_at": data["fetched_at"],
        "posts": [
            {
                "id": row.get("id"),
                "posted": row.get("posted"),
                "hook": row.get("hook"),
                "experiment": row.get("experiment", {}),
                "reach": row.get("reach", 0),
                "saved": row.get("saved", 0),
                "shares": row.get("shares", 0),
                "avg_watch_time": row.get("avg_watch_time", 0),
            }
            for row in data["posts"]
            if row.get("experiment")
        ],
    }
    LEDGER_PATH.write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")
    TIMING_PATH.write_text(experiments.timing_markdown(data.get("timing", [])), encoding="utf-8")
    print(f"\n[metrics] wrote {JSON_PATH.relative_to(ROOT)} "
          f"and {MD_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

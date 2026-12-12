"""Weekly batch: plan ten blog sources, write ten posts, render the images, and lay
everything out so it can be reviewed on a phone and posted with a copy-paste.

Run by .github/workflows/generate.yml every Sunday morning IST.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

from . import blog_pool, config, editorial, experiments, generate, render, sources, video
from .schema import check_voice, validate
from .llm import QuotaDeferred, LLMError


def pause_for_quota(exc) -> int:
    print(f'[paused] {exc} Completed posts and successful responses are saved.', flush=True)
    if out := os.getenv('GITHUB_OUTPUT'):
        with open(out, 'a', encoding='utf-8') as fh:
            fh.write('paused=true\n')
    if report := os.getenv('GITHUB_STEP_SUMMARY'):
        with open(report, 'a', encoding='utf-8') as fh:
            fh.write(f'Batch paused: {exc}\n\nNo partial approval PR was opened. The hourly scheduled run resumes saved work.\n')
    return 0


def save_repair(path: Path, feedback: str) -> None:
    """A rejected draft needs a new request, even if its error text repeats."""
    previous = path.read_text(encoding='utf-8') if path.exists() else ''
    match = re.search(r'^Repair revision: (\d+)$', previous, re.M)
    revision = int(match.group(1)) + 1 if match else 1
    path.write_text(f'Repair revision: {revision}\n{feedback}', encoding='utf-8')

DAY_INDEX = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}

# Set the BUILD_REELS repository variable to "false" if you would rather film
# every Reel yourself and only want the script.
BUILD_REELS = (os.getenv("BUILD_REELS") or "true").lower() != "false"


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or "post"


def next_week_dates(brand, today: dt.date) -> dict[str, dt.date]:
    """Map each slot to the next Monday, or an explicitly requested Monday.

    `BATCH_WEEK_START` is only used by a manual recovery run. It makes a
    missed Sunday batch recoverable on Monday without moving every post a
    week later. Scheduled runs deliberately leave it unset.
    """
    requested = (os.getenv("BATCH_WEEK_START") or "").strip()
    if requested:
        try:
            monday = dt.date.fromisoformat(requested)
        except ValueError as exc:
            raise ValueError("BATCH_WEEK_START must use YYYY-MM-DD") from exc
        if monday.weekday() != 0:
            raise ValueError("BATCH_WEEK_START must be a Monday")
    else:
        monday = today + dt.timedelta(days=(7 - today.weekday()) % 7 or 7)
    return {d: monday + dt.timedelta(days=i) for d, i in DAY_INDEX.items()}


def recent_titles(limit: int = 25) -> list[str]:
    """So the agent stops re-writing the same post every third week."""
    return [p["title"] for p in editorial.history() if p.get("title")][:limit]


def write_readable(post: dict, folder: Path, images: list[Path], problems: list[str]) -> None:
    """The copy-paste artefact. This is what you actually read on your phone."""
    lines: list[str] = []
    a = lines.append

    a(f"# {post.get('title', 'Untitled')}")
    a("")
    a(f"**{post.get('format', '').upper()}** · {post.get('pillar', '')} · goes live **{post.get('scheduled_for', 'TBD')}**")
    a("")
    a(f"> Targeting: `{post.get('primary_keyword', '')}`")
    if post.get("claim"):
        a(f">")
        a(f"> Claim: {post['claim']}")
    if post.get("useful_takeaway"):
        payoff = post["useful_takeaway"]
        a(f"> Useful takeaway ({payoff['kind']}): " + " / ".join(payoff['visible_steps']))
        a("> Editorial review: passed novelty, visible payoff and source-fidelity checks")
    if post.get('reader_decision'):
        a('> Reader decision: ' + post['reader_decision'].get('question',''))
        a('> New contribution: ' + post['reader_decision'].get('novelty',''))
    if post.get('hook_candidates'):
        a('> Hook alternatives: ' + ' / '.join(post['hook_candidates']))
        a('> Selected because: ' + post.get('hook_reason',''))
    if post.get('research_angle'):
        research = post['research_angle']
        a('> Research: ' + research.get('kind', 'development') + ' · event date ' + research.get('event_date', ''))
        for label, key in [('Reported fact', 'event_evidence'), ('Our view', 'angle'),
                           ('Why it matters', 'why_it_matters'), ('Tradeoff', 'tradeoff'), ('Caveat', 'caveat')]:
            a(f'> {label}: {research.get(key, "")}')
    if post.get('media_review',{}).get('approved'):
        a('> Rendered-media review passed: phone-size images, grid crop and sampled Reel frames. Approval is bound to these files.')
    evidence = post.get("evidence") or {}
    if isinstance(evidence, dict) and evidence.get("detail"):
        a(f">")
        a(f"> Proof ({evidence.get('type', 'unspecified')}): {evidence['detail']}")
        if evidence.get("source_url"):
            a(f"> Source: {evidence['source_url']}")
    preflight = post.get("source_preflight") or {}
    if isinstance(preflight, dict) and preflight.get("status") not in {None, "not_required"}:
        a(f">")
        a(f"> Source preflight: {preflight.get('status')}" +
          (f" (HTTP {preflight['http_status']})" if preflight.get("http_status") else ""))
    visual_kinds = post.get("rendered_visuals") or []
    if visual_kinds:
        a(f">")
        a(f"> Rendered infographics: {len(visual_kinds)} — {', '.join(visual_kinds)}")
    reel_assets = post.get("reel_assets") or {}
    if post.get("format") == "reel" and isinstance(reel_assets, dict):
        background = reel_assets.get("background") or {}
        music = reel_assets.get("music") or {}
        if isinstance(background, dict) and isinstance(music, dict):
            background_note = background.get("file") or background.get("source", "unknown")
            music_note = music.get("file") or music.get("source", "unknown")
            a(f">")
            a(f"> Reel assets: image `{background_note}` · music `{music_note}`")
    a("")

    if problems:
        a("## ⚠️ Check these before approving")
        a("")
        for p in problems:
            a(f"- {p}")
        a("")

    if post.get("format") == "carousel" and post.get("slides"):
        a("## Slides")
        a("")
        a(f"{len(images)} rendered images sit in this folder — upload them in filename order.")
        a("")
        for i, s in enumerate(post["slides"], 1):
            a(f"**{i}.** {s.get('kicker', '')}")
            a(f"### {s.get('headline', '')}")
            if s.get("body"):
                a(s["body"])
            # Embedded so the whole carousel is reviewable on a phone, in the
            # GitHub app, without downloading anything.
            if i <= len(images):
                a("")
                a(f"![slide {i}]({images[i - 1].name})")
            a("")

    if post.get("format") == "reel" and post.get("reel_script"):
        if images:
            a("## Cover")
            a("")
            a(f"![Reel cover]({images[0].name})")
            a("")
        a("## Reel script")
        a("")
        if (folder / "reel.mp4").exists():
            a("`reel.mp4` has been generated from this script and will publish "
              "automatically. Replacing media or editing copy requires a new rendered-media review before publishing.")
        else:
            a("No video generated. Film this and drop it in as `reel.mp4`.")
        a("")
        a("| Time | On screen | Voiceover | Direction |")
        a("|---|---|---|---|")
        for b in post["reel_script"]:
            a(
                f"| {b.get('timecode','')} | **{b.get('onscreen','')}** | "
                f"{b.get('voiceover','').replace('|','/')} | {b.get('direction','').replace('|','/')} |"
            )
        a("")

    a("## Caption — copy from here")
    a("")
    a("```")
    a(post.get("caption", "").rstrip())
    a("")
    a(" ".join(post.get("hashtags", [])[:5]))
    a("```")
    a("")
    a("## Alt text")
    a("")
    a("```")
    a(post.get("alt_text", ""))
    a("```")
    a("")

    if post.get("failure_mode"):
        a("## How this post could fail")
        a("")
        a(post["failure_mode"])
        a("")

    if post.get("sources"):
        a("## Sources")
        a("")
        for s in post["sources"]:
            a(f"- [{s.get('title', s.get('url',''))}]({s.get('url','')})")
        a("")

    (folder / "POST.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    if not config.api_key():
        want = "GOOGLE_API_KEY" if config.provider() == "gemini" else "ANTHROPIC_API_KEY"
        print(
            f"No API key found. Provider is '{config.provider()}', so add {want} "
            "to your repository secrets (Settings → Secrets and variables → Actions).",
            file=sys.stderr,
        )
        return 1

    print(f"[setup] provider={config.provider()} model={config.model_name()}")

    brand = config.load_brand()
    system_prompt = config.load_system_prompt(brand)
    pillars = brand.pillars
    today = dt.datetime.now(brand.timezone).date()
    dates = next_week_dates(brand, today)

    batch_dir = config.QUEUE_DIR / f"{dates['mon']:%Y-%m-%d}"
    batch_dir.mkdir(parents=True, exist_ok=True)
    seen = recent_titles()
    memory = editorial.history()
    automated_slots = [s for s in brand.slots if pillars.get(s["pillar"]) and pillars[s["pillar"]].automate]
    daily = None
    try:
        if os.getenv('DAILY_GENERATION', '').lower() == 'true' or (batch_dir/'DAILY_GENERATION.json').exists():
            from .daily_generation import DailyDraft
            daily = DailyDraft(batch_dir, brand, today)
            brand = daily.brand
            automated_slots = [s for s in brand.slots if pillars.get(s['pillar']) and pillars[s['pillar']].automate]
            plan, decisions = daily.prepare(memory)
        else:
            plan = blog_pool.week_plan(batch_dir, automated_slots, pillars, memory)
            from .content_strategy import decision_plan
            decisions = decision_plan(batch_dir, plan, memory)
        extras = brand.optional_slots if daily else brand.raw['schedule'].get('optional_slots', [])
        automated_slots = [s for s in automated_slots + extras
                           if f"{s['day']}-{s['time']}" in plan]
        print(f"[sources] {len(plan)} distinct sources planned; retries reuse SOURCE_PLAN.json")
    except QuotaDeferred as exc:
        return pause_for_quota(exc)
    except Exception as exc:
        print(f"[blog] Cannot build a source-backed week: {exc}", file=sys.stderr)
        return 1
    summary: list[str] = []
    failures: list[str] = []
    reel_count = 0      # rotates music/background so two Reels differ
    carousel_count = 0  # same idea for carousel hook photos
    reel_slots = [f"{s['day']}-{s['time']}" for s in automated_slots if s['format'] == 'reel']
    carousel_slots = [f"{s['day']}-{s['time']}" for s in automated_slots if s['format'] == 'carousel']

    for slot in automated_slots:
        slot_key = f"{slot['day']}-{slot['time']}"
        if slot['format'] == 'reel':
            reel_count = reel_slots.index(slot_key)
        elif slot['format'] == 'carousel':
            carousel_count = carousel_slots.index(slot_key)
        pillar = pillars.get(slot["pillar"])
        if not pillar or not pillar.automate:
            print(f"[skip] {slot['pillar']} is marked manual")
            continue

        slot_time, schedule_experiment = experiments.choose_slot_time(
            slot, dates[slot["day"]]
        )
        when = f"{dates[slot['day']]:%a %d %b} {slot_time} IST"
        prefix = f"{slot['day']}-{slot_time.replace(':', '')}-"
        existing = list(batch_dir.glob(prefix + "*/post.json"))
        existing += list((config.APPROVED_DIR / batch_dir.name).glob(prefix + "*/post.json"))
        existing += list((config.PUBLISHED_DIR / batch_dir.name).glob(prefix + "*/post.json"))
        if existing:
            old = json.loads(existing[0].read_text(encoding="utf-8"))
            summary.append(f"- **{when}** — [{old.get('title')}]({existing[0].parent.name}/POST.md)")
            if slot['format'] == 'reel':
                reel_count += 1
            else:
                carousel_count += 1
            continue
        if daily and not daily.start():
            continue
        article = dict(plan[f"{slot['day']}-{slot['time']}"])
        article['_editorial_plan'] = decisions[f"{slot['day']}-{slot['time']}"]
        article['_reel_variant'] = ('short_explainer' if f"{slot['day']}-{slot['time']}" in reel_slots[:2]
                                    else 'standard_explainer')
        if brand.raw['schedule'].get('early_payoff_test'):
            article['_early_payoff'] = True
            if article['_reel_variant'] == 'short_explainer':
                article['_reel_variant'] = 'first_frame_test'
        repair_path = batch_dir / f'{prefix}REPAIR.txt'
        slot_brief = blog_pool.article_brief(article)
        if repair_path.exists():
            slot_brief += '\nPREVIOUS DRAFT FAILED. Repair these specific problems:\n' + repair_path.read_text(encoding='utf-8')
        print(f"[write] {pillar.name} · {slot['format']} · {when}")

        try:
            post = generate.generate_post(
                brand, system_prompt, pillar, slot["format"], when, slot_brief, seen,
                editorial_history=memory, source_article=article,
            )
        except Exception as exc:
            if isinstance(exc, ValueError):
                save_repair(repair_path, str(exc))
            if isinstance(exc, QuotaDeferred):
                if daily:
                    daily.quota_wait()
                return pause_for_quota(exc)
            if daily and isinstance(exc, LLMError):
                daily.quota_wait()
                print(f'[daily] Provider unavailable; saved work will resume: {exc}', file=sys.stderr)
                return 1
            failures.append(f"{pillar.name}: {type(exc).__name__}: {exc}")
            print(f"[write] FAILED for {pillar.name}: {type(exc).__name__}: {exc}", file=sys.stderr)
            continue

        scheduled = dt.datetime.combine(
            dates[slot["day"]],
            dt.time.fromisoformat(slot_time),
            tzinfo=brand.timezone,
        )
        post["scheduled_for"] = scheduled.isoformat()
        post["status"] = "draft"
        post["content_version"] = max(4, post.get('content_version', 0))
        post["source"] = article.get("source", "blog")
        if article.get('research_angle'):
            post['research_angle'] = article['research_angle']
        post["source_url"] = article["link"]
        post["source_title"] = article["title"]
        post["schedule_experiment"] = schedule_experiment
        post["experiment"] = experiments.post_metadata(post, schedule_experiment)
        post["source_preflight"] = sources.preflight(post.get("evidence") or {})
        evidence = post.get("evidence") or {}
        if (isinstance(evidence, dict) and evidence.get("type") == "source"
                and evidence.get("source_url") and not post.get("sources")):
            post["sources"] = [{
                "title": evidence.get("detail") or "Supporting source",
                "url": evidence["source_url"],
            }]
        seen.append(post.get("title", ""))

        folder = batch_dir / f"{prefix}{slugify(post.get('title', pillar.id))}"
        folder.mkdir(parents=True, exist_ok=True)

        images: list[Path] = []
        try:
            if post.get("format") == "carousel":
                images = render.render_carousel(post, brand, folder, index=carousel_count)
                carousel_count += 1
            elif post.get("format") == "reel":
                cover = render.render_reel_cover(post, brand, folder)
                images = [cover] if cover else []
        except Exception as exc:
            print(f"[render] FAILED for {folder.name}: {exc}", file=sys.stderr)

        # Reels get a kinetic-typography video built from the script, so they
        # can publish without you filming anything. A hand-filmed reel.mp4
        # dropped into the folder is never overwritten.
        if post.get("format") == "reel" and BUILD_REELS:
            try:
                if video.build_reel(post, brand, folder, index=reel_count):
                    post["video"] = "reel.mp4"
                reel_count += 1
            except Exception as exc:
                print(f"[video] FAILED for {folder.name}: {type(exc).__name__}: {exc}", file=sys.stderr)

        post["images"] = [p.relative_to(config.ROOT).as_posix() for p in images]
        if not images or (post.get("format") == "reel" and BUILD_REELS and not (folder / "reel.mp4").exists()):
            failures.append(f"{folder.name}: required rendered media missing")
            continue
        post["rendered_visuals"] = experiments.visual_manifest(post)
        problems = validate(post) + check_voice(post, brand.voice.get("banned_phrases", []))
        if problems:
            failures.append(f"{folder.name}: final quality check failed: {'; '.join(problems)}")
            continue
        try:
            from .media_review import review_media
            post['media_review'] = review_media(post, folder)
        except Exception as exc:
            if isinstance(exc, QuotaDeferred):
                if daily:
                    daily.quota_wait()
                return pause_for_quota(exc)
            if daily and isinstance(exc, LLMError):
                daily.quota_wait()
                print(f'[daily] Media review will resume after provider recovery: {exc}', file=sys.stderr)
                return 1
            failures.append(f'{folder.name}: rendered-media review failed: {exc}')
            if not isinstance(exc, LLMError):
                save_repair(repair_path, str(exc))
            continue
        repair_path.unlink(missing_ok=True)
        post["warnings"] = problems

        (folder / "post.json").write_text(json.dumps(post, indent=2, ensure_ascii=False), encoding="utf-8")
        write_readable(post, folder, images, problems)
        memory.append(editorial.snapshot(post))

        flag = " ⚠️" if problems else ""
        summary.append(
            f"- **{when}** · {pillar.name} · {post.get('format')} — "
            f"[{post.get('title','untitled').strip()}]({folder.name}/POST.md){flag}"
        )

    (batch_dir / "README.md").write_text(
        "\n".join(
            [
                f"# Week of {dates['mon']:%d %B %Y}",
                "",
                f"{len(summary)} posts drafted. Open each POST.md, read the caption,",
                f"Source mix: {sum(a.get('source') != 'recent_development' for a in plan.values())} blog posts; "
                f"{sum(a.get('source') == 'recent_development' for a in plan.values())} developments/case studies.",
                "check the images. Merge this pull request to approve the whole batch.",
                "Delete a folder before merging to drop that post.",
                "",
                *summary,
                "",
                "⚠️ means the post tripped a content-quality check — do not merge it unchanged.",
            ]
        ),
        encoding="utf-8",
    )

    expected = len(automated_slots)
    print(f"[done] {len(summary)}/{expected} posts written to {batch_dir}")
    # Expose the batch path to later workflow steps.
    if out := os.getenv("GITHUB_OUTPUT"):
        with open(out, "a", encoding="utf-8") as fh:
            fh.write(f"batch_dir={batch_dir.relative_to(config.ROOT).as_posix()}\n")
            fh.write(f"week={dates['mon']:%Y-%m-%d}\n")
            fh.write(f"count={len(summary)}\n")
            fh.write(f"expected={expected}\n")
            fh.write(f"ready={str(daily.ready() if daily else not failures and len(summary) == expected).lower()}\n")

    # A partial week is a failure too. Shipping a quiet nine-post PR when one
    # scheduled slot failed is how cadence regresses without anybody noticing.
    if daily and not failures:
        daily.ready()
        if daily.state.get('overdue'):
            print('[daily] Saved batch has missed publication slots; reschedule before approval.', file=sys.stderr)
            return 1
        print('[daily] Saved progress; weekly approval opens only when the complete week is ready.')
        return 0
    if failures or len(summary) != expected:
        print("\n[FAILED] The batch is incomplete. Reasons:", file=sys.stderr)
        for f in failures or [f"expected {expected} automated slots, wrote {len(summary)}"]:
            print(f"  - {f}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Publish anything that has been approved and is now due.

Approval is the pull request merge: merging moves a batch from content/queue
into content/approved. This script runs hourly, finds approved posts whose
scheduled time has passed, publishes them, and files them under
content/published so they are never published twice. Posts that missed their
window are retired to content/skipped instead — never to published, which
would make the repo claim something went out when it did not.

With PUBLISH_ENABLED unset it does a full dry run and prints exactly what it
would have done — which is how you should run it for the first fortnight.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import sys
from pathlib import Path

from . import config, publish
from .schema import check_voice, validate


# Two guards against dumping a backlog onto the account in one go. A pile of
# posts appearing at once on a young account reads as spam, which is the one
# thing you cannot undo. Both are overridable as repository variables.
MAX_PER_RUN = int(os.getenv("MAX_PUBLISH_PER_RUN") or 2)
STALE_AFTER_HOURS = float(os.getenv("STALE_AFTER_HOURS") or 24)

# Set by the "Publish now" option on the workflow. Ignores both the schedule
# and the staleness rule and pushes the oldest approved post straight out.
# The point is to test the Instagram connection on its own, without waiting
# for a slot to come round.
FORCE = (os.getenv("FORCE_PUBLISH") or "false").strip().lower() == "true"


def due_posts(now: dt.datetime) -> tuple[list[Path], list[Path]]:
    """Return (ready to publish, too stale to bother).

    A post more than STALE_AFTER_HOURS past its slot has missed its moment —
    Monday's carousel going out on Thursday evening helps nobody. Those get
    archived unpublished rather than queued up behind the current ones.
    """
    ready: list[Path] = []
    stale: list[Path] = []

    for f in sorted(config.APPROVED_DIR.rglob("post.json")):
        try:
            post = json.loads(f.read_text(encoding="utf-8"))
        except Exception as exc:
            print(f"[skip] unreadable {f}: {exc}", file=sys.stderr)
            continue
        if post.get("status") in {"published", "held"}:
            continue
        when = post.get("scheduled_for")
        if not when:
            continue

        if FORCE:
            # Nothing is early and nothing is stale when you've asked for it
            # by hand.
            ready.append(f)
            continue

        scheduled = dt.datetime.fromisoformat(when)
        if scheduled > now:
            continue

        overdue_hours = (now - scheduled).total_seconds() / 3600
        (stale if overdue_hours > STALE_AFTER_HOURS else ready).append(f)

    # Oldest first, so a small backlog drains in the order it was written.
    ready.sort(key=lambda p: json.loads(p.read_text(encoding="utf-8"))["scheduled_for"])
    return ready, stale


def archive(folder: Path, published: bool = True) -> None:
    """Genuinely published posts and retired ones go to different folders.

    Filing a post that never went out under `published/` makes the repo lie
    about what happened, which is worse than losing the file.
    """
    root = config.PUBLISHED_DIR if published else config.SKIPPED_DIR
    dest = root / folder.parent.name / folder.name
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        shutil.rmtree(dest)
    shutil.move(str(folder), str(dest))


def music_delivery_problems(post: dict, folder: Path) -> list[str]:
    if post.get("format") == "still":
        return ["Music delivery unavailable on the image-only publisher"]
    if post.get("format") == "carousel":
        from .carousel_music import validate_carousel
        from .media_review import approval_valid
        try:
            validate_carousel(post, folder)
            if not approval_valid(post, folder):
                return ["Music carousel requires exact rendered media approval"]
        except Exception as exc:
            return [f"Music carousel held: {exc}"]
    return []


def main() -> int:
    brand = config.load_brand()
    now = dt.datetime.now(brand.timezone)

    # Print the resolved configuration every run. When publishing silently
    # does nothing, the reason is nearly always visible in these four lines.
    print(
        f"[setup] now={now:%Y-%m-%d %H:%M %Z} · publish_enabled={config.PUBLISH_ENABLED}\n"
        f"[setup] ig_user_id={'set' if config.IG_USER_ID else 'MISSING'} · "
        f"token={'set' if config.IG_ACCESS_TOKEN else 'MISSING'} · api={config.IG_API_VERSION}\n"
        f"[setup] asset_base_url={config.ASSET_BASE_URL or 'MISSING'}\n"
        f"[setup] approved={len(list(config.APPROVED_DIR.rglob('post.json')))} "
        f"queued={len(list(config.QUEUE_DIR.rglob('post.json')))} · "
        f"max_per_run={MAX_PER_RUN} stale_after={STALE_AFTER_HOURS:g}h"
    )

    if FORCE:
        print("[force] publishing the oldest approved post regardless of schedule")

    pending, stale = due_posts(now)

    # Retire anything that missed its window, so it never publishes late and
    # never clogs the queue behind current posts.
    for f in stale:
        post = json.loads(f.read_text(encoding="utf-8"))
        print(f"[stale] skipping {f.parent.name} — was due {post.get('scheduled_for')}")
        if not config.PUBLISH_ENABLED:
            continue
        post["status"] = "skipped"
        post["skipped_reason"] = f"more than {STALE_AFTER_HOURS:g}h past its slot"
        f.write_text(json.dumps(post, indent=2, ensure_ascii=False), encoding="utf-8")
        # Keep the video: a skipped post has not been used, and tools/reschedule.py
        # can put it back into rotation later. Only a published post's video
        # gets deleted, since that one has served its purpose.
        archive(f.parent, published=False)
    if stale:
        print(
            f"[stale] retired {len(stale)} post(s) UNPUBLISHED — they are in "
            "content/skipped/, not content/published/. Run the Reschedule "
            "workflow to put them back into rotation."
        )

    # Generation is not the only path into approved/. This stops an older
    # hand-edited or blog-derived post bypassing the opening/evidence contract
    # just because it reached the publisher before the new gate existed.
    quality_checked: list[Path] = []
    for f in pending:
        post = json.loads(f.read_text(encoding="utf-8"))
        problems = validate(post, require_visuals=post.get("content_version", 1) >= 2) + check_voice(
            post, brand.voice.get("banned_phrases", [])
        )
        if post.get('content_version', 0) >= 4:
            from .media_review import approval_valid
            try:
                if not approval_valid(post, f.parent):
                    problems.append('Rendered media approval is missing or content changed after review')
            except (OSError, ValueError):
                problems.append('Reviewed media cannot be verified')
        if not problems:
            quality_checked.append(f)
            continue
        post["status"] = "held"
        post["quality_hold"] = problems
        if config.PUBLISH_ENABLED:
            f.write_text(json.dumps(post, indent=2, ensure_ascii=False), encoding="utf-8")
        print(
            f"[hold] {f.parent.name}: content-quality gate failed — "
            + "; ".join(problems),
            file=sys.stderr,
        )
    pending = quality_checked

    if not pending:
        print(f"[publish] nothing eligible as of {now:%Y-%m-%d %H:%M %Z}")
        return 0

    limit = 1 if FORCE else MAX_PER_RUN
    if len(pending) > limit:
        print(
            f"[publish] {len(pending)} due, publishing {limit} this run "
            f"and the rest on later runs — spacing them out deliberately"
        )
        pending = pending[:limit]

    if not config.PUBLISH_ENABLED:
        print("[publish] DRY RUN — PUBLISH_ENABLED is not true. Would publish:")
        for f in pending:
            post = json.loads(f.read_text(encoding="utf-8"))
            imgs = [f.parent / Path(p).name for p in post.get("images", [])]
            ok = sum(1 for p in imgs if p.exists())
            note = f"{ok}/{len(imgs)} images"
            audio_problems = music_delivery_problems(post, f.parent)
            if audio_problems:
                print(f"  · HOLD {f.parent.name}: " + "; ".join(audio_problems))
                continue
            if post.get("format") == "carousel":
                note += f"; {len(post['carousel_videos'])} verified music video children"
            if post.get("format") == "reel":
                vid = f.parent / "reel.mp4"
                note = (
                    f"video {vid.stat().st_size / 1_000_000:.1f} MB"
                    if vid.exists()
                    else "NO VIDEO — will be held"
                )
            print(
                f"  · {post.get('scheduled_for')} · {post.get('format')} · "
                f"{post.get('title', '').strip()} · {note}"
            )
        return 0

    if not (config.IG_USER_ID and config.IG_ACCESS_TOKEN):
        print("[publish] IG_USER_ID / IG_ACCESS_TOKEN missing", file=sys.stderr)
        return 1

    # What is already on the account. Checked against every post before it is
    # sent, so a lost commit can never cause the same thing to post twice.
    try:
        already_live = publish.recent_captions()
    except Exception:
        print('[publish] Cannot verify existing media; withholding this run to avoid duplicates', file=sys.stderr)
        return 1
    if already_live:
        print(f"[publish] {len(already_live)} existing posts read for duplicate checking")

    failures = 0
    held_no_video: list[str] = []
    for f in pending:
        folder = f.parent
        post = json.loads(f.read_text(encoding="utf-8"))

        first_line = (post.get("caption") or "").strip().splitlines()[0].strip().lower()[:90] \
            if post.get("caption") else ""
        if first_line and first_line in already_live:
            matches = already_live[first_line]
            exact = [m for m in matches if (m.get('caption') or '').strip() == publish._full_caption(post).strip()]
            known_ids = {str(json.loads(p.read_text(encoding='utf-8')).get('media_id') or '')
                         for p in config.PUBLISHED_DIR.rglob('post.json')}
            recover = len(exact) == 1 and exact[0].get('timestamp') and str(exact[0]['id']) not in known_ids
            if recover:
                post.update(status='published', published_at=exact[0]['timestamp'], media_id=exact[0]['id'])
                print(f'[recover] {folder.name}: exact caption matched a real Instagram media record')
            else:
                post.update(status='skipped', skipped_reason='Caption opening already live; not a new publication',
                            duplicate_of=[m['id'] for m in matches])
                print(f'[dupe] {folder.name}: retained as skipped, not counted as a publication')
            f.write_text(json.dumps(post, indent=2, ensure_ascii=False), encoding="utf-8")
            archive(folder, published=bool(recover))
            continue
        # Reconcile real already-live receipts first; audio rules block NEW
        # sends, not recovery of an actual prior publication or duplicate.
        fmt = post.get("format")
        audio_problems = music_delivery_problems(post, folder)
        if audio_problems:
            post["status"] = "held"
            post["quality_hold"] = audio_problems
            f.write_text(json.dumps(post, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"[hold] {folder.name}: " + "; ".join(audio_problems), file=sys.stderr)
            continue
        # Images live beside post.json. Resolve by filename rather than by the
        # path recorded at generation time — the folder moves from queue/ to
        # approved/ to published/, and the recorded path goes stale.
        images = [folder / Path(p).name for p in post.get("images", [])]
        missing = [p.name for p in images if not p.exists()]
        if missing:
            print(f"[hold] {folder.name}: missing images {missing}", file=sys.stderr)
            continue
        fmt = post.get("format")

        try:
            if fmt == "carousel" and len(images) >= 2:
                from .carousel_music import video_names
                media_id = publish.publish_carousel(post, [folder / name for name in video_names(post)])
            elif fmt == "still" and images:
                media_id = publish.publish_image(post, images[0])
            elif fmt == "reel":
                video = folder / "reel.mp4"
                if not video.exists():
                    held_no_video.append(folder.name)
                    print(
                        f"[hold] {folder.name}: NO reel.mp4 — this Reel cannot publish. "
                        "Drop a video into that folder, or it will be retired unpublished "
                        f"once it is {STALE_AFTER_HOURS:g}h past its slot."
                    )
                    continue
                cover = images[0] if images else None
                media_id = publish.publish_reel(
                    post,
                    publish.asset_url(video),
                    publish.asset_url(cover) if cover else None,
                )
            else:
                print(f"[hold] {folder.name}: nothing publishable for format={fmt}")
                continue
        except Exception as exc:
            failures += 1
            print(f"[publish] FAILED {folder.name}: {exc}", file=sys.stderr)
            continue

        post["status"] = "published"
        post["published_at"] = dt.datetime.now(brand.timezone).isoformat()
        post["media_id"] = media_id
        if first_line:
            already_live.setdefault(first_line, []).append({'id':media_id,
                'timestamp':post['published_at'], 'caption':publish._full_caption(post)})
        f.write_text(json.dumps(post, indent=2, ensure_ascii=False), encoding="utf-8")

        # The video is on Instagram now. Keeping a copy in git would add a few
        # megabytes a week to a repository that never forgets anything.
        used_video = folder / "reel.mp4"
        if used_video.exists():
            used_video.unlink()
            (folder / ".generated-reel").unlink(missing_ok=True)

        archive(folder)
        print(f"[publish] live: {post.get('title')} → media {media_id}")

    if held_no_video:
        print(
            f"\n[warn] {len(held_no_video)} Reel(s) held for a missing video: "
            + ", ".join(held_no_video),
            file=sys.stderr,
        )
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())

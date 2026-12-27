# RM continuous Instagram production
Author: Rachit Mishra
Status: recurring production contract for @byrachitmishra only.

## Ownership and cadence
- The weekly ChatGPT task **Roop** (Sundays 13:00 Asia/Kolkata, first Jan 3, 2027) owns evidence refresh, future calendar planning, creative treatment selection, actual specialist rendering where supported, QA and a single owner-review PR per batch.
- Keep a rolling 21 calendar-day coverage buffer (today inclusive). Run `python -m agent.rolling_coverage --days 21` in a fresh checkout. The audit is read-only and does not inspect remote open PRs; check those separately before writing. No new job is required when already covered.
- Existing daily GitHub monthly production action remains the offline carousel/specialist-brief fallback for the current cycle; the existing owner-review merge action is the only path to the approved queue; existing publisher alone posts due approved media. Never create a competing publisher or duplicate a GitHub job. No change to PUBLISH_ENABLED, tokens, posting dates or existing approvals.
- The initial 2026-12-28 through 2027-01-26 calendar was fully approved (9 Reels and 4 carousels; PRs #28 and #30). Those exact assets and schedule remain immutable.

## Rolling-cycle maintenance
At a weekly run whose horizon extends beyond the current cycle, plan the next cycle beginning the calendar day after the previous cycle ends. Archive exact current plan and copy under editorial/archive/<start>/ (if identical files already exist, retain them; do not overwrite immutable archive). Keep 30 distinct idea records, 13 distinct feed dates, a 30-day cycle and matching curated copy for each planned idea. New IDs must not overlap historical ideas in meaning or reuse old content; folder IDs must be numeric and fit existing approval naming (01–99); avoid reusing (id,date) pairs. Retain historic production / approved / published / skipped assets and prior PRs. Pick dates based on current evidence and available coverage, preserve every still-valid approved date, and keep the nearest week ahead of deadline. For future cycles the test suite checks relative dates rather than hard-coded 2026 assumptions; the first cycle has an immutable fixture for regression tests. Commit updated cycle only in a reviewed PR; if the cycle still contains unresolved future posts, continue tracking them from approved/review PRs and archived plan. Never silently drop them.

## Production and approval
For each vacant slot, evaluate concept-specific visual treatment and alternative (see CREATIVE_DIRECTION.md). Apply `editorial/MOTION_DIRECTION.md` to every new Reel and check transitions as well as steady frames. Actual moving imagery for Reels, purpose-built carousels, real proof where required, existing RM lockup, bottle green, paper, charcoal and Inter. Use Blender Bridge or local Blender only when available and free; use free authorized tools and original audio. Do not claim a static image sequence is cinematic animation, invent real personal anecdotes or measure fictitious results. Any unavailable capability produces a clearly held item. All rendered media must pass source/rights, originality, actual video playback/frame and phone-readable label QA, schema/voice validation, 1080x1920 H.264/AAC or appropriate JPEG dimensions, and exact manifest SHA256. Use the existing `editorial/production/YYYY-MM-DD-rm-NN/` structure and `rm-production/` PR branch. Include caption, cover, actual media, editable source when possible and review manifest. Never merge a new media PR without Rachit's specific approval; original batch approval is not blanket future approval. Owner merge queues exact reviewed bytes; never post directly or publish unapproved material.

## Weekly report
Report next 21-day calendar and earliest uncovered date; distinguish approved/published, review-ready, vacant, held and skipped. Inspect existing PRs to avoid duplicate media. Include actual links to ready assets and one review PR, if material. If there is no gap or issue, concise confirmation only. Track aggregate performance privately, no credentials, owner data or unpublished employer material in Git; no paid services. If scheduled environment lacks Blender, render tools or GitHub, report it rather than pretending the task produced a video.

## Test commands
`python -m unittest discover -s tests -p 'test_instagram_intelligence.py' -v`
`python -m unittest discover -s tests -p 'test_monthly_production.py' -v`
`python -m unittest discover -s tests -p 'test_rolling_coverage.py' -v`

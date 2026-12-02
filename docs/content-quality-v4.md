# Content quality update — November 30, 2026

The ten-post/blog-first mix below is historical. New plans use the
[research-led calendar](research-led-content.md), with ten to fifteen posts.
Generation and recovery timing now follow [daily generation](daily-generation.md).

The calendar remains ten posts (five carousels and five Reels), with the existing bottle-green theme and solid backgrounds.
Scheduled monthly newsletter runs now render previews outside the queue, so they cannot automatically add an eleventh Instagram post. A deliberate manual run with preview disabled still requires its own approval PR.

## What changes for new batches

- Plan the whole week around distinct reader decisions before drafting. Use at most two posts per topic cluster; blogs remain the main source, with at most two researched developments.
- Remember the actual visible takeaways from recent posts. Reject repeated decision keys and the demonstrated legacy repetitions about AI approvals, adjective-based prompts and AI ignoring websites. The editorial reviewer handles other semantic overlaps.
- Generate three hook candidates and record why the selected promise matches the visible tool. Start the useful example/action by panel two.
- Record claim-level excerpts, source URLs, scope and whether a statement is a fact, hypothetical example or proposed advice. Reject fabricated excerpts and uncovered quantitative assertions. A valid source quote alone does not establish truth; the reviewer must check meaning and caveats.
- Simplify Reel thumbnails to a large headline and specific payoff signal. Keep infographics inside the video. Two of the five Reels test a readable 20–35-second format; the others retain the existing explainer treatment. This is an observational format experiment, not a controlled causal test.
- Review rendered phone-size slides, centre-cropped covers and sampled frames from the actual MP4. Verify an audio stream. Bind approval to a hash of copy and media, so later edits cannot bypass review. A human still approves the batch PR.
- Persist visual repair feedback for a retry. Keep v4 checkpoints separate from older unapproved drafts. Treat model gateway timeouts as service failures and move to the next available model.
- Retain real Instagram IDs and timestamps when recovering an exact lost publication. Caption-opening collisions are skipped rather than logged as fake publications. If the duplicate lookup fails, publishing waits.
- Fetch metrics every six hours. Missing values stay null. Save first available observations at 24–36 hours and 168–180 hours, with actual age recorded; missed windows stay missing. Compare these age groups separately and label paid/organic distribution unknown unless recorded. Watch-time fields remain raw milliseconds.

## Review and recovery

Quota recovery (December 2): generation starts Wednesday at 06:00 IST and checks hourly during the scheduled generation window described below. Completed or open-review weeks are skipped. Each run makes one batch attempt, preserving provider cooldowns instead of immediately resetting them three times. Minute limits respect the provider's retry delay (at least 60 seconds); daily or zero allowances move to another available model without a futile immediate retry. The live diagnostic found three responsive models and two retired 2.5 models; retired models are excluded from automatic selection.

The subsequent full-run check also exposed an incomplete weekly-plan response. The planner now receives every required slot explicitly and corrections identify missing keys. Source reuse prioritises the longest-unused article before publication freshness; it no longer immediately recycles newly approved sources when the archive has few unused articles. An obsolete source selection can be repaired only before any decision plan or complete post exists; authored batches retain their assignments.

Successful model responses are checkpointed under the batch's ignored `.llm-cache`, keyed by exact prompts, messages (including image data), provider/model and output budget. Errors and live web searches are never cached. Cache recovery never bypasses content or media validation. Infrastructure errors do not become editorial rewrite instructions. Every historic reader decision remains in prompt memory, with full visible examples restricted to the closest six; deterministic repetition checks still use the complete records. These changes reduce quota demand and allow work to resume across quota-reset windows. They cannot increase a provider account's allowance or guarantee external availability.

The December 1 live run exposed duration and evidence-transcription failures. Short Reels now receive an explicit six-beat word budget consistent with the renderer's reading-time formula, overriding older longer-format guidance. The v4 prompt schema no longer requests a cover diagram. After copy edits, evidence repair selects exact existing visible text and source passages by index; the independent editorial reviewer still checks whether the passage actually supports the claim. Invalid indices or unsupported mappings do not pass the gate. Text-quality failures now persist alongside visual feedback for the next checkpoint recovery.

`POST.md` shows the chosen reader decision, novelty, hook alternatives, source, rendered media and review status. A failed slot remains unapproved and is retried; the agent never fills it with generic content just to reach ten.

For a deliberate copy/media edit, run `python -m agent.media_review path/to/post-folder` with a configured model key, then review the changed PR. This does not publish anything. Existing approved v1–v3 batches retain their original contract.

The checks reduce avoidable repetition and publishing mistakes. They do not guarantee increased reach, model availability or error-free factual judgment. Assess saves, sends and watch time over comparable observation windows; follower growth needs account-level evidence rather than inference from views.

## Instagram archive action

On November 30, 40 recommended carousel posts were archived through Instagram's bulk manager. The profile count changed from 136 to 96. Nothing was deleted. The remaining 53 recommended Reels could not be archived through the Chrome UI, which offered Delete only; they were left unchanged. The exact action manifest is retained in the local audit output.

## Google quota pause and resume

Google remains the configured provider; no backup-provider key is required.
Daily quota errors persist a wait until the next midnight in America/Los_Angeles
(with a one-minute margin). Short-window limits honor the provider retry hint.
The wait is saved inside the private weekly checkpoint, alongside successful
model responses and completed posts, so a new runner does not forget it.

The Wednesday–Sunday generation window checks hourly. While all candidate
models are waiting, the batch reports `paused`, preserves its checkpoint, and
does not open a partial review PR. After the wait expires, it tries Google
again and resumes unfinished work. A review PR requires all ten complete posts.
Content, evidence and rendered-media quality checks remain mandatory.

This handles renewable API quotas, not account funding: depleted billing credits
or disabled billing still require replenishment in the provider account. Service
outages and content-validation errors remain visible failures, with saved work
available to the next scheduled attempt. Hourly runs depend on GitHub Actions
schedule delivery and available runner minutes; they are not exact timers.

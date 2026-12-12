# Daily generation, weekly approval

Research collection remains daily at 04:45 IST. Drafting runs at 06:00, 14:00
and 18:00 IST every day. These are recovery opportunities, not three batches:
the saved daily ledger permits two drafting attempts per day, or three on Sunday.
Quality failures consume an attempt; a provider interruption or quota wait
preserves the allowance so the unfinished work can resume after recovery.
Google daily waits and successful responses remain saved across runners.

Monday through Sunday build the following Monday–Sunday publication calendar.
Only the next daily allowance receives source assignments and editorial
decisions. Unassigned slots remain open to newer research on subsequent days.
Started work stays fixed so retries reuse paid-for progress. Five base slots
remain blog-led; the other five can use verified developments and cases.
Optional slots are retained for older checkpointed schedules.
The green theme, music folder, evidence checks and rendered-media review remain.
Asset rotation follows the weekly slot order across daily runs.

A new batch opens one approval PR on Sunday only when all ten posts are
complete. Daily partial progress never opens an approval PR. Existing
saved full-week plans retain their sources and can finish under the daily cap;
they become reviewable when complete, without waiting for another Sunday.
Merging remains the approval step; nothing is force-published.

The ledger, source assignments, decisions, media and model response cache are
checkpointed after each run. Recovery artifacts are retained for twenty-one
days. This limits routine demand; it cannot guarantee external availability,
replenish billing credits, or produce a complete week through an extended outage.
If fewer than ten posts pass by the weekly deadline, approval remains blocked.
The active week is remembered in the repository so a Monday rollover does not
abandon unfinished work. It resumes automatically until offered for approval.
If a prolonged outage means publication slots have already passed, approval is
blocked and the run reports that rescheduling is needed; old posts are never
force-published or silently described as ready.

The daily mode is enabled in the GitHub workflow. Local recovery also recognises
an existing DAILY_GENERATION.json checkpoint. The legacy full-batch path remains
available for explicit local use when no daily checkpoint exists.

From the December 21 batch, the active weekly cap is ten: five Reels and five
carousels. The first two Reel slots test three or four beats at a readable
12–20 seconds; the other three keep the standard duration for comparison.
Reels give a useful example or instruction on the first frame. Carousels
show a copyable item on slide two. Older approved batches are unchanged.
The Metrics workflow captures the first available observation in the 24–36h
and 168–180h windows after actual publication. The report includes age, reach,
saves, shares, Reel watch time versus runtime and available feed conversion.

Tests simulate seven daily runs, same-day retries, a quota interruption followed
by recovery, Sunday approval, a quiet ten-post week, immutable reserved decisions,
existing batch compatibility, and stable Reel music rotation.

# Research-led weekly content

Generation now follows [daily drafting with weekly approval](daily-generation.md).
The source mix below is assigned incrementally, not frozen in one weekly call.

Daily collection runs at 04:45 IST through the existing research workflow. It
reads public publisher feeds and article bodies from Marketing Dive, MarTech,
Manufacturing Dive, Supply Chain Dive, Google and Meta. It does not require an
Instagram login, scrape private accounts, or spend model quota during collection.
Reports in `state/research` record dates, article text, theme coverage and feed
errors. This is daily monitoring, not a real-time breaking-news service.

New weekly plans consider the latest available seven days, even when drafting
several days before Monday. Google selects relevant developments and documented
case studies across the five agreed themes. Each selected item needs an exact
source excerpt establishing the event and date, a distinct point of view, a
practical tool, a tradeoff and a caveat. Publication date alone is insufficient.
Company claims must remain attributed; no invented results, personal experience,
causality or popularity. Existing brand restrictions still apply.
New research assignments are rejected if the event would be more than fourteen
days old at the intended publication slot, rather than judging freshness only
on the day the batch is drafted.

The normal calendar has ten slots. Up to five verified research items replace
blog slots; further qualifying research activates up to five extra carousel
slots. This preserves at least five blog posts and allows up to ten research-led
posts, for a maximum of fifteen. Quiet weeks stay at ten; weak news never earns
an extra slot. Cases are selected on merit, not forced to meet a quota. Publisher,
event and topic diversity checks reduce repetition. Event identifiers remain in
content memory across publishers and weeks.

The extra slots are Tuesday 08:30, Thursday 08:30, Saturday 19:00, Sunday 19:00
and Wednesday 13:00 IST. The existing bottle-green design, five base Reel slots,
music assets, and human approval process remain. Source and decision plans are
saved before writing. Existing ten-post checkpoints and approved batches retain
their assignments and size; the new mix applies to new plans.

Research selection quota failures pause generation instead of silently freezing
a blog-only week. Completed posts and quota waits remain checkpointed. Review
PRs require the complete planned count, whether ten, twelve or fifteen. Every
post still passes evidence, novelty, useful-content and rendered-media checks.
Research metadata appears in each POST.md so the approving reviewer can assess
the source, date, interpretation and caveats. Dates are stated explicitly;
developments are not presented as live facts on a later publication day.

Validation covers RSS/Atom, article extraction, date windows, unsupported event
evidence, duplicate events, quota propagation, legacy plans, intermediate batch
sizes, and a fifteen-slot pause/resume integration test. Live feed collection is
tested separately from model-generated content; passing tests does not mean a
new fifteen-post batch has been generated or approved.

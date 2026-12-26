"""Offline, draft-only Instagram editorial orchestrator. No network or publisher imports."""
from __future__ import annotations
import argparse, datetime as dt, json
from pathlib import Path
from .creative_director import choose_creative, routing_summary
ROOT = Path(__file__).resolve().parents[1]
PLAN_FILE = ROOT / "editorial/instagram_plan.json"

def load_plan(path=PLAN_FILE):
    plan = json.loads(Path(path).read_text(encoding="utf-8"))
    ids = [i["id"] for i in plan["ideas"]]
    if len(ids) != 30 or len(set(ids)) != 30:
        raise ValueError("Expected exactly 30 distinct ideas")
    if sum(p["weight"] for p in plan["pillars"].values()) != 100:
        raise ValueError("Pillar weights must sum to 100")
    for idea in plan["ideas"]:
        if idea["pillar"] not in plan["pillars"] or idea["format"] not in {"reel","carousel","photo_essay"}:
            raise ValueError("Invalid idea classification")
        choose_creative(idea)
    slots = plan["calendar"]
    offsets = [s["offset"] for s in slots]
    if len(slots) != 13 or len(set(offsets)) != 13 or any(not 0 <= n < plan["days"] for n in offsets):
        raise ValueError("Expected 13 distinct feed slots across the month")
    if any(s["id"] not in ids for s in slots) or len({s["id"] for s in slots}) != 13:
        raise ValueError("Calendar must use distinct existing ideas")
    for slot in slots:
        dt.time.fromisoformat(slot["time_ist"])
        if slot.get("creative_direction_override"):
            original=next(i for i in plan["ideas"] if i["id"]==slot["id"])
            choose_creative({**original,"creative_direction":slot["creative_direction_override"]})
    if plan["guardrails"]["publish"] or plan["guardrails"]["paid_tools"] or plan["guardrails"]["private_analytics_in_repo"]:
        raise ValueError("Draft-only guardrails may not be disabled")
    return plan

def build_pack(plan, start):
    ideas = {i["id"]: i for i in plan["ideas"]}
    posts = []
    for slot in sorted(plan["calendar"], key=lambda x: x["offset"]):
        idea = ideas[slot["id"]]
        if slot.get("creative_direction_override"):
            idea={**idea,"creative_direction":slot["creative_direction_override"]}
        date = start + dt.timedelta(days=slot["offset"])
        posts.append({**idea, "series":plan["pillars"][idea["pillar"]]["series"],
                      "date":date.isoformat(), "time_ist":slot["time_ist"],
                      "status":"draft_only", "publish_eligible":False,
                      "creative_decision":choose_creative(idea),
                      "review_hours":[24,72,168],
                      "checklist":["Verify claim and source/date; label illustrative examples",
                                   "Use original or licensed media; obtain permissions",
                                   "Check first frame, phone legibility and subtitles",
                                   "Owner reviews copy and footage; no auto-post"]})
    return {"author":plan["author"],"start":start.isoformat(),
            "end":(start+dt.timedelta(days=plan["days"]-1)).isoformat(),
            "status":"draft_only","creative_mix":routing_summary(posts),"posts":posts}

def write_pack(pack, output):
    output = Path(output).resolve()
    # Never place a draft where legacy promotion or publishing can find it.
    if (ROOT/"content").resolve() in (output, *output.parents):
        raise ValueError("Output must stay outside content/ (legacy publishing tree)")
    output.mkdir(parents=True,exist_ok=True)
    (output/"review_pack.json").write_text(json.dumps(pack,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    lines = ["# Instagram editorial review pack",f"Author: {pack['author']}",
             f"Period: {pack['start']} to {pack['end']}", "DRAFT ONLY. No publication or paid service.",
             "| Date (IST) | Time | Series | Format | Treatment | Hook | KPI |","|---|---|---|---|---|---|---|"]
    for p in pack["posts"]:
        lines.append(f"| {p['date']} | {p['time_ist']} | {p['series']} | {p['format']} | {p['creative_decision']['treatment']} | {p['hook']} | {p['primary_kpi']} |")
    for p in pack["posts"]:
        lines.extend(["",f"## {p['date']}: {p['hook']}",p["creative"],"Keywords: "+", ".join(p["keywords"])])
        decision=p["creative_decision"]
        lines.extend([f"**Treatment:** {decision['treatment']}",
                      f"**Alternative:** {decision.get('alternative', 'review required')}",
                      f"**Why:** {decision['reason']}",
                      f"**Production route:** {decision['route']}",
                      f"**Character:** {'yes' if decision['character'] else 'no'}"])
        for field in ("cover","script","caption","evidence","asset"):
            if p.get(field): lines.append(f"**{field.title()}:** {p[field]}")
        for field in ("shots","slides","prompts"):
            if p.get(field): lines.extend(f"- {x}" for x in p[field])
        lines.extend("- [ ] "+x for x in p["checklist"])
    (output/"REVIEW.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    return output

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--start",help="YYYY-MM-DD; defaults to the baseline calendar")
    ap.add_argument("--output",default="preview/instagram-intelligence")
    args=ap.parse_args()
    plan=load_plan()
    start=dt.date.fromisoformat(args.start or plan["start"])
    print(write_pack(build_pack(plan,start),args.output))

if __name__=="__main__":
    main()


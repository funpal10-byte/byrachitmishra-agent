"""Read-only RM rolling 21-day coverage audit. No network or publishing."""
from __future__ import annotations
import argparse, datetime as dt, hashlib, json
from pathlib import Path
from zoneinfo import ZoneInfo
from .instagram_intelligence import load_plan,build_pack,ROOT
IST=ZoneInfo("Asia/Kolkata")

def read_json(p):
    return json.loads(p.read_text(encoding="utf-8"))

def manifest_valid(folder):
    try:
        post=read_json(folder/"post.json")
        m=read_json(folder/"review_manifest.json")
        needed={"post.json",*post["images"],*([post.get("video","reel.mp4")] if post["format"]=="reel" else [])}
        if not m.get("review_required") or set(m["files"])!=needed:
            return False
        return all(name==Path(name).name and hashlib.sha256((folder/name).read_bytes()).hexdigest()==digest
                   for name,digest in m["files"].items())
    except (OSError,ValueError,KeyError,TypeError):
        return False

def index_posts(root):
    records=[]
    for directory,kind in (("editorial/production","staged"),("content/queue","queued"),
                           ("content/approved","approved"),("content/published","published"),
                           ("content/skipped","skipped")):
        for path in sorted((root/directory).rglob("post.json")):
            try:
                p=read_json(path); when=dt.datetime.fromisoformat(p["scheduled_for"])
                if when.tzinfo is None:
                    continue
                when=when.astimezone(IST)
                state=kind
                if kind=="staged":
                    state="review_ready" if manifest_valid(path.parent) else "invalid_staged"
                elif kind=="approved":
                    names=[*p.get("images",[]),*([p.get("video","reel.mp4")] if p.get("format")=="reel" else [])]
                    if p.get("status")!="approved" or not (p.get("media_review") or {}).get("approved") or not names or not all(n==Path(n).name and (path.parent/n).is_file() for n in names):
                        state="invalid_approved"
                records.append({"id":p.get("rm_id"),"rm":bool(p.get("rm_monthly")),"date":when.date().isoformat(),
                                "time":when.strftime("%H:%M"),"state":state,"path":str(path.relative_to(root))})
            except (OSError,ValueError,KeyError,TypeError):
                # Unreadable records are separately reported rather than invented as coverage.
                records.append({"state":"unreadable","path":str(path.relative_to(root))})
    return records

def audit(plan, today, root=ROOT, horizon_days=21):
    if horizon_days<1:raise ValueError("positive horizon required")
    root=Path(root);end=today+dt.timedelta(days=horizon_days-1)
    start=dt.date.fromisoformat(plan["start"]);cycle_end=start+dt.timedelta(days=plan["days"]-1)
    records=index_posts(root);slots=[]
    priority={"published":7,"approved":6,"skipped":5,"review_ready":4,"queued":3,"invalid_approved":2,"invalid_staged":1}
    for s in build_pack(plan,start)["posts"]:
        day=dt.date.fromisoformat(s["date"])
        if not today<=day<=end:continue
        exact=[r for r in records if r.get("rm") and r.get("id")==s["id"] and r.get("date")==s["date"] and r.get("time")==s["time_ist"]]
        other=[r for r in records if r.get("date")==s["date"] and r.get("time")==s["time_ist"] and r not in exact]
        best=max(exact,key=lambda r:priority.get(r["state"],0),default=None)
        state=best["state"] if best else "collision" if other else "vacant"
        slots.append({"date":s["date"],"time_ist":s["time_ist"],"idea_id":s["id"],"hook":s["hook"],
                      "treatment":s["creative_decision"]["treatment"],"state":state,
                      "path":best["path"] if best else None,"collisions":[r["path"] for r in other]})
    return {"as_of":today.isoformat(),"horizon_end":end.isoformat(),"cycle_start":start.isoformat(),
            "cycle_end":cycle_end.isoformat(),"next_cycle_start":(cycle_end+dt.timedelta(days=1)).isoformat(),
            "next_cycle_required":end>cycle_end,"slots":slots,
            "needs_attention":[s for s in slots if s["state"] not in {"approved","published","review_ready"} or s["collisions"]],
            "unreadable_records":[r["path"] for r in records if r["state"]=="unreadable"],
            "note":"Local committed repository only. Also inspect open production PRs and actual Instagram publishing status. Review-ready is not approved."}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--as-of");ap.add_argument("--days",type=int,default=21)
    a=ap.parse_args();today=dt.date.fromisoformat(a.as_of) if a.as_of else dt.datetime.now(IST).date()
    print(json.dumps(audit(load_plan(),today,horizon_days=a.days),indent=2,ensure_ascii=False))

if __name__=="__main__":main()

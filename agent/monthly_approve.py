"""Promote only owner-merged RM production folders after verifying exact review files.
The human merge is the review receipt; automated checks are not a visual/editorial approval.
"""
from __future__ import annotations
import argparse, datetime as dt, shutil, re
from pathlib import Path
from . import config,editorial
from .schema import validate,check_voice
from .media_review import fingerprint
from .monthly_production import STAGING,read,write,sha,validate_media,IST
def approve(changed,pr,reviewer,now=None):
    now=now or dt.datetime.now(IST)
    owner='funpal10-byte'
    if reviewer!=owner:raise ValueError('Owner merge required')
    result=[]
    for name in sorted(set(changed)):
        p=Path(name)
        if not re.fullmatch(r'editorial/production/\d{4}-\d{2}-\d{2}-rm-\d{2}/review_manifest\.json',name):continue
        folder=config.ROOT/p.parent
        if not (folder/'post.json').exists():continue
        post=read(folder/'post.json');manifest=read(folder/'review_manifest.json')
        if not post.get('rm_monthly') or manifest.get('review_required') is not True:raise ValueError('Wrong source/manifest')
        needed={'post.json',*post['images'],*(['reel.mp4'] if post['format']=='reel' else [])}
        if post['format']=='carousel':
            from .carousel_music import validate_carousel
            needed.update(validate_carousel(post,folder))
        if set(manifest['files'])!=needed or not all(x==Path(x).name for x in needed):raise ValueError('Invalid manifest')
        if any(sha(folder/x)!=manifest['files'][x] for x in needed):raise ValueError('Review bytes changed')
        if dt.datetime.fromisoformat(post['scheduled_for'])<=now:
            result.append((folder.name,'expired; no late publishing'));continue
        # Exact slot uniqueness across all publisher states plus same-date collisions.
        conflict=False
        for base in (config.QUEUE_DIR,config.APPROVED_DIR,config.PUBLISHED_DIR,config.SKIPPED_DIR):
            for f in base.rglob('post.json'):
                prior=read(f)
                if prior.get('scheduled_for')==post['scheduled_for'] or (prior.get('rm_id')==post.get('rm_id') and str(prior.get('scheduled_for'))[:10]==str(post['scheduled_for'])[:10]):
                    conflict=True;break
            if conflict:break
        if conflict:result.append((folder.name,'duplicate/collision held'));continue
        problems=validate(post)+check_voice(post,config.load_brand().voice.get('banned_phrases',[]))+editorial.duplicate_problems(post,editorial.history(now))
        if problems:result.append((folder.name,'quality held: '+ '; '.join(problems)));continue
        validate_media(post,folder)
        # Explicit owner PR merge authorizes these exact media bytes. Do not imply an automated vision model reviewed them.
        post['media_review']={'approved':True,'fingerprint':fingerprint(post,folder),'method':'owner_merged_review_pr','reviewer':reviewer,'pr':pr}
        post['status']='approved';dest=config.APPROVED_DIR/post['scheduled_for'][:10]/folder.name
        if dest.exists():raise ValueError('Destination already exists')
        dest.mkdir(parents=True)
        for x in needed-{'post.json'}:shutil.copy2(folder/x,dest/x)
        write(dest/'post.json',post)
        result.append((folder.name,'approved for existing publisher'))
    return result
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--changed-file',type=Path,required=True);ap.add_argument('--pr',required=True);ap.add_argument('--reviewer',required=True);a=ap.parse_args()
    print(approve(a.changed_file.read_text().splitlines(),a.pr,a.reviewer))

"""Monthly agent: plan -> evidence/rights gate -> Blender -> brand composition -> QA -> immutable review pack.
No LLM, network research, paid API or Instagram calls. PR merge is the owner's media approval.
"""
from __future__ import annotations
import argparse, datetime as dt, json, os, shutil, subprocess, hashlib, re
from pathlib import Path
from zoneinfo import ZoneInfo
from PIL import Image,ImageDraw,ImageFont,ImageOps,ImageColor
from . import config,theme,editorial
from .schema import validate,check_voice
from .instagram_intelligence import load_plan,build_pack
from .creative_director import choose_creative
ROOT=config.ROOT
STAGING=ROOT/'editorial'/'production'
IST=ZoneInfo('Asia/Kolkata')
COPY=ROOT/'editorial'/'monthly_copy.json'
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def write(p,obj):p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def run(cmd):subprocess.run([str(x) for x in cmd],check=True,timeout=1800)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def visual(a,b):return {'kind':'checklist','items':[{'label':'Observe','detail':a[:48]},{'label':'Compare','detail':b[:48]}],'note':'Illustrative editorial exercise'}
def make_post(idea,spec):
    panels=spec['panels'];fmt=idea['format'];hook=spec['hook']
    p={'content_version':4,'rm_monthly':True,'rm_id':idea['id'],'status':'draft',
       'title':hook,'pillar':{'brands':'b2b_brand','behavior':'b2b_brand','ai':'ai_in_practice','career':'inside_the_org','photo':'photography_travel'}[idea['pillar']],
       'format':fmt,'primary_keyword':spec['keyword'],'claim':spec['claim'],'hook':hook,
       'caption':hook+'\n\n'+spec['caption'],'alt_text':("Original stylized 3D illustration and RM editorial text: "+hook)[:100],
       'hashtags':['#ByRachitMishra','#TheresAReason' if idea['pillar']=='behavior' else '#TheAIExperiment' if idea['pillar']=='ai' else '#BehindTheBrand','#ConsumerPsychology' if idea['pillar']=='behavior' else '#AIMarketing' if idea['pillar']=='ai' else '#BrandDesign'],
       'evidence':{'type':'source' if spec.get('source_url') else 'framework','detail':spec['evidence']},
       'claim_support':[{'claim':spec['claim'],'source_excerpt':spec['evidence'],'source_url':spec.get('source_url',''),'scope':'Illustrative; no guaranteed outcome','basis':'Source-backed interpretation' if spec.get('source_url') else 'Original practical exercise'}],
       'failure_mode':'Illustration may look like a measured finding; identify it explicitly.',
       'useful_takeaway':{'kind':'checklist','visible_steps':panels[-3:-1]},
       'cta':spec['cta'],'scheduled_for':dt.datetime.combine(dt.date.fromisoformat(idea['date']),dt.time.fromisoformat(idea['time_ist']),IST).isoformat(),
       'series':idea['series'],'author':'Rachit Mishra','rm_scene':spec['scene'],
       'rm_creative':idea.get('creative_decision') or choose_creative(idea)}
    if spec.get('source_url'):p['evidence']['source_url']=spec['source_url']
    if fmt=='carousel':
        p['slides']=[{'headline':v,**({'visual':visual(v,panels[min(i+1,len(panels)-1)])} if 0<i<len(panels)-1 else {})} for i,v in enumerate(panels)]
        p['images']=[f'slide-{i+1:02d}.jpg' for i in range(len(panels))]
    elif fmt=='reel':
        p['reel_script']=[{'timecode':f'{i*4//60}:{i*4%60:02d}-{(i+1)*4//60}:{(i+1)*4%60:02d}','onscreen':v,'voiceover':v,**({'visual':visual(v,panels[min(i+1,len(panels)-1)])} if 1<=i<=2 else {})} for i,v in enumerate(panels)]
        p['reel_cover']={'headline':spec['cover'],'signal':'Illustrative example','layout':'signal'}
        p['images']=['reel-cover.jpg'];p['video']='reel.mp4'
    else:raise ValueError('Unsupported production format')
    return p
def font(size,bold=True):
    env=os.getenv('RM_BOLD_FONT' if bold else 'RM_REGULAR_FONT')
    candidates=[env, '/usr/share/fonts/truetype/artifacts/inter/Inter_700Bold.ttf' if bold else '/usr/share/fonts/truetype/artifacts/inter/Inter_400Regular.ttf',
      '/usr/share/fonts/truetype/inter/Inter-Bold.ttf' if bold else '/usr/share/fonts/truetype/inter/Inter-Regular.ttf']
    if not any(x and Path(x).is_file() for x in candidates):
        x=subprocess.check_output(['fc-match','-f','%{file}','Inter:style='+('Bold' if bold else 'Regular')],text=True).strip(); candidates.append(x)
    f=next((x for x in candidates if x and Path(x).is_file()),None)
    if not f:raise RuntimeError('Inter font missing')
    return ImageFont.truetype(f,size)
def wrapped(d,text,box,maxsize,palette,bold=True):
    x,y,w,h=box
    for size in range(maxsize,27,-2):
        f=font(size,bold);lines=[];line=''
        for word in text.split():
            candidate=(line+' '+word).strip()
            if d.textlength(candidate,font=f)>w and line:lines.append(line);line=word
            else:line=candidate
        lines.append(line)
        if len(lines)*int(size*1.13)<=h and max(d.textlength(l,font=f) for l in lines)<=w:
            for i,l in enumerate(lines):d.text((x,y+i*int(size*1.13)),l,font=f,fill=palette)
            return
    raise ValueError('Text exceeds safe area')
def frame(post,panel,scene,out,role,cover=False,vis=None):
    reel=post['format']=='reel';W,H=1080,1920 if reel else 1350
    design=config.load_brand().design; p=theme.palette(design,role)
    if not design.get('show_logo',True):raise ValueError('RM logo disabled in brand config')
    im=Image.new('RGB',(W,H),p['bg']);d=ImageDraw.Draw(im);top=285 if reel else 75
    d.text((76,top),post['series'].upper(),font=font(31),fill=p['accent'])
    wrapped(d,panel,(76,top+65,900,225 if reel else 220),90 if reel else 74,p['ink'])
    vis_top=top+300;vis_h=650 if reel else 480
    source=Image.open(scene).convert('RGB')
    if 'grayscale' in panel.lower(): source=ImageOps.grayscale(source).convert('RGB')
    img=ImageOps.fit(source,(928,vis_h));im.paste(img,(76,vis_top))
    d.rectangle((76,vis_top,1004,vis_top+vis_h),outline=p['rule'],width=2)
    extra=post['reel_cover']['signal'] if cover else ('ILLUSTRATIVE VISUAL' if reel else 'ORIGINAL ILLUSTRATION')
    d.text((76,vis_top+vis_h+24),extra,font=font(29,False),fill=p['ink_soft'])
    if vis:
        for k,item in enumerate(vis['items']):
            wrapped(d, item['label']+': '+item['detail'],(76,vis_top+vis_h+69+k*42,928,40),30,p['ink'],False)
    # Actual supplied RM lockup, never recreated; bottom-left, centered for grid crop.
    footer=1440 if reel else 1205;d.line((76,footer,1004,footer),fill=p['rule'],width=2)
    variant='light' if p['ground']=='inverted' else 'dark'
    logo_path=ROOT/'brand'/'logo'/f'logo-{variant}.png'
    if not logo_path.exists():raise FileNotFoundError('RM approved logo missing')
    logo=Image.open(logo_path).convert('RGBA');logo.thumbnail((int(design['logo_width']),95));im.paste(logo,(76,footer+24),logo)
    d.text((1004,footer+35),design['handle_mark'],font=font(27,False),fill=p['ink_soft'],anchor='ra')
    im.save(out,quality=94,subsampling=0)
def validate_media(p,folder):
    for name in p['images']:
        with Image.open(folder/name) as im:
            if im.size!=(1080,1920 if p['format']=='reel' else 1350) or im.format!='JPEG':raise ValueError('Wrong image dimensions or type')
    if p['format']=='reel':
        meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(folder/'reel.mp4')]))
        video=next(x for x in meta['streams'] if x['codec_type']=='video');audio=next(x for x in meta['streams'] if x['codec_type']=='audio')
        if (video['width'],video['height'],video['codec_name'],audio['codec_name'])!=(1080,1920,'h264','aac'):raise ValueError('Unexpected reel streams')
        run(['ffmpeg','-v','error','-i',folder/'reel.mp4','-f','null','-'])
def render(p,folder):
    if not p.get('rm_creative', {}).get('offline_ready') or p['format'] != 'carousel':
        raise ValueError('Specialist production required; still-image renderer may not substitute')
    folder.mkdir(parents=True,exist_ok=False)
    with __import__('tempfile').TemporaryDirectory() as tmp:
        tmp=Path(tmp);scene=tmp/'scene.png'
        run(['blender','-b','-t','4','--python',ROOT/'blender/editorial_scene.py','--',p['rm_scene'],scene])
        if p['format']=='carousel':
            for i,s in enumerate(p['slides']):
                frame(p,s['headline'],scene,folder/p['images'][i], 'hook' if i==0 else 'close' if i==len(p['slides'])-1 else 'body',vis=s.get('visual'))
        else:
            frame(p,p['reel_cover']['headline'],scene,folder/'reel-cover.jpg','reel_cover',True)
            segments=[]
            for i,s in enumerate(p['reel_script']):
                still=tmp/f'{i}.jpg';frame(p,s['onscreen'],scene,still,'reel_cover',vis=s.get('visual'))
                seg=tmp/f'{i}.mp4';voice=tmp/f'{i}.wav';script=tmp/f'{i}.txt';script.write_text(s['voiceover'].replace('₹',' rupees '),encoding='utf-8')
                # Local free synthetic preview voice. No music or paid model. Reviewer must listen.
                if shutil.which('espeak-ng'):run(['espeak-ng','-v','en-in','-s','165','-f',script,'-w',voice])
                else:run(['ffmpeg','-v','error','-y','-f','lavfi','-i',f'flite=textfile={script}:voice=slt',voice])
                duration=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(voice)],text=True))
                seconds=max(4.0,duration+.25)
                # Preserve speech; timings correspond to actual clip duration.
                start=sum(x[1] for x in segments);end=start+seconds
                s['timecode']=f'{int(start)//60}:{int(start)%60:02d}-{int(end)//60}:{int(end)%60:02d}'
                run(['ffmpeg','-v','error','-y','-loop','1','-i',still,'-i',voice,'-t',f'{seconds:.3f}','-af','apad','-vf','scale=1080:1920,fps=24','-c:v','libx264','-preset','veryfast','-crf','20','-pix_fmt','yuv420p','-c:a','aac','-ar','48000','-b:a','128k',seg])
                segments.append((seg,seconds))
            listing=tmp/'concat.txt';listing.write_text(''.join(f"file '{x[0]}'\n" for x in segments))
            run(['ffmpeg','-v','error','-y','-f','concat','-safe','0','-i',listing,'-c','copy','-metadata','author=Rachit Mishra','-movflags','+faststart+use_metadata_tags',folder/'reel.mp4'])
    problems=validate(p)+check_voice(p,config.load_brand().voice.get('banned_phrases',[]))
    if problems:raise ValueError('; '.join(problems))
    validate_media(p,folder);write(folder/'post.json',p)
    names=['post.json']+p['images']+(['reel.mp4'] if p['format']=='reel' else [])
    (folder/'POST.md').write_text('# '+p['hook']+'\n\n'+p['caption']+'\n\n'+p['evidence']['detail']+'\n\n**Review actual assets and listen to narration before merging.**\n',encoding='utf-8')
    if p['format']=='carousel':
        # No review manifest until the music-bearing assets and independent
        # listening QA have been finalized by agent.carousel_music.
        (folder/'POST.md').write_text(
            (folder/'POST.md').read_text(encoding='utf-8')+
            '\n**Music pending: run agent.carousel_music prepare/finalize before owner review.**\n',
            encoding='utf-8')
    else:
        write(folder/'review_manifest.json',{'files':{x:sha(folder/x) for x in names},'review_required':True,'voice':'espeak-ng synthetic preview'})
def existing_ids():
    ids=set()
    for root in [STAGING,config.QUEUE_DIR,config.APPROVED_DIR,config.PUBLISHED_DIR,config.SKIPPED_DIR]:
        for f in root.rglob('post.json'):
            p=read(f)
            if p.get('rm_monthly'):ids.add((p.get('rm_id'),str(p.get('scheduled_for',''))[:10]))
    return ids
def plan_work(now,all_slots=False):
    plan=load_plan();pack=build_pack(plan,dt.date.fromisoformat(plan['start']));specs=read(COPY);existing=existing_ids()
    for idea in pack['posts']:
        spec=specs[str(idea['id'])];day=dt.date.fromisoformat(idea['date']);key=(idea['id'],idea['date'])
        if day<now.date() or key in existing:continue
        if not all_slots and day>now.date()+dt.timedelta(days=10):continue
        yield idea,spec
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--all',action='store_true');ap.add_argument('--as-of');ap.add_argument('--plan-only',action='store_true');a=ap.parse_args()
    now=dt.datetime.fromisoformat(a.as_of).replace(tzinfo=IST) if a.as_of else dt.datetime.now(IST)
    status=[]; specialist_briefs=[]
    for idea,spec in plan_work(now,a.all):
        decision=idea.get('creative_decision') or choose_creative(idea)
        if spec.get('blocked') or not decision['offline_ready']:
            reason=spec.get('blocked') or 'Specialist must supply actual reviewed media; still-image preview is not a substitute.'
            status.append({'id':idea['id'],'date':idea['date'],'state':'blocked' if spec.get('blocked') else 'specialist production required','reason':reason,'creative_decision':decision})
            specialist_briefs.append({'idea':idea,'copy':spec,'creative_decision':decision,'reason':reason,'publish_eligible':False})
            continue
        p=make_post(idea,spec);problems=validate(p)+check_voice(p,config.load_brand().voice.get('banned_phrases',[]))+editorial.duplicate_problems(p,editorial.history(now))
        if problems:status.append({'id':idea['id'],'date':idea['date'],'state':'held','reason':'; '.join(problems)});continue
        if not a.plan_only:
            folder=STAGING/f"{idea['date']}-rm-{idea['id']:02d}"
            try:
                render(p,folder)
            except Exception as exc:
                print(f"Render failed for {idea['id']}: {exc}",file=__import__('sys').stderr)
                if folder.exists():shutil.rmtree(folder)
                status.append({'id':idea['id'],'date':idea['date'],'state':'render failed','reason':'See workflow log; not queued'}); continue
        status.append({'id':idea['id'],'date':idea['date'],'state':('music preparation required' if p['format']=='carousel' else 'ready for review') if not a.plan_only else 'validated'})
    print(json.dumps(status,ensure_ascii=False,indent=2))
    if not a.plan_only and status:
        STAGING.mkdir(parents=True,exist_ok=True);write(STAGING/'status.json',status)
        write(STAGING/'specialist_briefs.json',specialist_briefs)
if __name__=='__main__':main()

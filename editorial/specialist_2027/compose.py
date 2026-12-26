"""RM original motion-design assembly. Author: Rachit Mishra."""
from PIL import Image,ImageDraw,ImageFont,ImageOps
from pathlib import Path
import json,sys,math,subprocess,os
R=Path(__file__).resolve().parent
P={p['id']:p for p in json.loads((R/'plan.json').read_text())}
ID=int(sys.argv[1]); p=P[ID]
W,H=1080,1920;FPS=12 if ID in (16,27) else 24;DUR=24
DARK=(22,24,26);PAPER=(245,244,241);GREEN=(0,106,78);MINT=(128,199,170);GOLD=(203,168,109);GRAY=(112,124,121);MID=(43,51,49);WHITE=(252,251,248)
reg='/usr/share/fonts/truetype/artifacts/inter/Inter_400Regular.ttf'; bold='/usr/share/fonts/truetype/artifacts/inter/Inter_700Bold.ttf'
from functools import lru_cache
@lru_cache(maxsize=100)
def font(sz,b=True):return ImageFont.truetype(bold if b else reg,sz)
logo=Image.open(R/'assets/logo.png').convert('RGBA');logo.thumbnail((200,76),Image.Resampling.LANCZOS)
def clamp(x): return max(0,min(1,x))
def ease(x):x=clamp(x);return x*x*(3-2*x)
def lerp(a,b,q):return a+(b-a)*q
def rect(d,xy,fill,r=18,outline=None,width=1):d.rounded_rectangle(tuple(map(int,xy)),radius=r,fill=fill,outline=outline,width=width)
def label(d,text,x,y,size=32,color=PAPER,b=True,anchor='mm'):d.text((int(x),int(y)),text,font=font(size,b),fill=color,anchor=anchor)
def wrap(d,text,x,y,w,sz,b=True,c=PAPER,align='center'):
 f=font(sz,b);words=text.split();lines=[];line=''
 for word in words:
  if d.textlength((line+' '+word).strip(),font=f)>w and line:lines.append(line);line=word
  else:line=(line+' '+word).strip()
 lines.append(line)
 for i,line in enumerate(lines):d.text((x,y+i*int(sz*1.16)),line,font=f,fill=c,anchor='ma' if align=='center' else 'la')
def arrow(d,x,y,x2,y2,c=MINT,w=5):
 d.line((x,y,x2,y2),fill=c,width=w);a=math.atan2(y2-y,x2-x);d.polygon([(x2,y2),(x2-19*math.cos(a-.50),y2-19*math.sin(a-.50)),(x2-19*math.cos(a+.50),y2-19*math.sin(a+.50))],fill=c)
def frame(n):
 t=n/FPS;i=min(5,int(t//4));q=ease((t-i*4)/.66); im=Image.new('RGB',(W,H),DARK);d=ImageDraw.Draw(im)
 # Full-screen studio animation: crop around the moving objects; captions added as separate editorial layer.
 if ID in (16,27):
  file=R/'renders'/('16wide' if ID==16 else str(ID))/f'frame_{min(288,int(t*12)+1):04}.jpg'
  im=Image.open(file).convert('RGB').resize((W,H),Image.Resampling.LANCZOS)
  # Dark gradients behind text, not over the central object.
  scrim=Image.new('RGBA',(W,H));sd=ImageDraw.Draw(scrim)
  for y in range(320):sd.line((0,y,W,y),fill=(15,20,19,int(200*(1-y/320))))
  for y in range(1300,H):sd.line((0,y,W,y),fill=(15,20,19,int(215*(y-1300)/(H-1300))))
  im=Image.alpha_composite(im.convert('RGBA'),scrim).convert('RGB');d=ImageDraw.Draw(im)
  if ID==16:
   texts=['SHAPE','SILHOUETTE','MATERIAL','SPACING','REMOVE THE LOGO','WHAT DOES IT SAY?']
   rect(d,(285,350,795,420),DARK,24);label(d,texts[i],540,386,31,MINT)
  else:
   for x,txt in [(325,'CLEAR PATH'),(755,'UNCERTAIN PATH')]:rect(d,(x-185,370,x+185,428),DARK,20);label(d,txt,x,399,25,MINT if x<400 else GOLD)
 else:
  # Continuous animated editorial graphics; all assets are original.
  if ID==11:
   # A campaign spotlight pulses while the delivery touchpoints build a connected foundation.
   y=510-20*math.sin(t*.7)
   glow=max(0,1-ease((t-7)/5))
   for k in range(5,0,-1):
    r=95+k*27; col=tuple(int(lerp(DARK[j],GOLD[j],.10*glow*k/5)) for j in range(3));d.ellipse((540-r,y-r,540+r,y+r),fill=col)
   rect(d,(235,y-120,845,y+170),PAPER,30);rect(d,(270,y-90,810,y+100),GREEN,18);label(d,"THE PROMISE",540,y-35,54);label(d,"Campaign",540,y+53,30,MINT,False)
   # Foundation joins four touchpoints from left to right.
   labels=['Product','Service','Support','Trust'];start=8
   for j,txt in enumerate(labels):
    z=ease((t-start-j*1.35)/1.1);x=120+j*220; top=1115-int(280*z)
    if z>0:
     rect(d,(x,top,x+190,1130),GREEN if j!=2 or t>16 else (155,94,47),16);label(d,txt,x+95,top+56,30)
   d.line((150,1170,930,1170),fill=MINT,width=5)
   if i>=3:label(d,"DELIVERY",540,1228,30,MINT)
   if i==5:rect(d,(287,1284,793,1350),GREEN,20);label(d,"PROMISE = EXPERIENCE",540,1317,27,PAPER)
  elif ID==20:
   # Illustrative ad and timed reveal, not an interface screenshot.
   if t<4 or t>=20:
    phase=ease((t%4)/.8);rect(d,(155,420,925,1200),MID,38)
    d.ellipse((340,490,740,890),outline=MINT,width=12);a=(t*80)%360;d.arc((340,490,740,890),start=-90,end=-90+min(360,(t%4)*120),fill=GOLD,width=20)
    label(d,"3",540,680,150);label(d,"SECONDS",540,800,45,MINT)
    label(d,"Practical creative test",540,1060,36,PAPER,False)
   elif t<7:
    rect(d,(160,380,920,1270),PAPER,32);label(d,"REFILL",540,485,85,GREEN)
    label(d,"A reusable water bottle",540,590,31,DARK,False)
    # Designed bottle silhouette; own fictional ad.
    rect(d,(375,720,705,1090),GREEN,70);rect(d,(447,660,633,740),GREEN,16);rect(d,(435,625,645,681),GOLD,12);rect(d,(400,850,680,956),MINT,18);label(d,"750 mL",540,900,41,DARK)
    label(d,"For your daily commute",540,1180,36,GREEN)
    label(d,"ILLUSTRATIVE AD",540,323,28,MINT)
    remaining=max(0,3-(t-4));rect(d,(200,1310,880,1330),MID,10);rect(d,(200,1310,200+680*remaining/3,1330),MINT,10)
   else:
    rect(d,(160,390,920,1260),MID,40);label(d,"AD HIDDEN",540,480,34,MINT)
    sections=[("01","What was offered?"),("02","Who was it for?")]
    for j,(num,txt) in enumerate(sections):
     y=670+j*220;active=i>=3+j;rect(d,(210,y-72,870,y+72),GREEN if active else DARK,22);label(d,num,270,y,32,MINT);label(d,txt,575,y,39,PAPER)
    label(d,"If unclear: simplify the message.",540,1150,30,PAPER,False)
  elif ID==24:
   # A continuous reorganization of 12 cards, three meaningful groups.
   progress=ease((t-7.8)/4.2);focus=ease((t-14)/4)
   cols=[(78,145,117),(168,139,86),(117,150,142)]
   for j in range(12):
    row,col=divmod(j,4);x0=115+col*235;y0=500+row*220
    group=j//4; rr=j%4;x1=160+group*305;y1=449+rr*160
    x=lerp(x0,x1,progress);y=lerp(y0,y1,progress)
    w=lerp(190,150,progress);h=lerp(178,125,progress)
    fill=tuple(int(lerp(MID[k],cols[group][k],progress)) for k in range(3))
    if focus>.15 and group!=1:fill=tuple(int(lerp(fill[k],DARK[k],focus*.65)) for k in range(3))
    rect(d,(x,y,x+w,y+h),fill,20,outline=MINT if focus>.5 and group==1 and rr==0 else None,width=5)
    label(d,f"{j+1:02d}",x+w/2,y+h/2,42,WHITE)
   if progress>.5:
    for j,txt in enumerate(['DAILY','TRAVEL','WORK']):label(d,txt,235+j*305,397,27,MINT)
   if i>=4:rect(d,(266,1180,814,1265),GREEN,26);label(d,"Choose by purpose",540,1223,38,PAPER)
 # RM exact logo + safe-area footer. Visible subtitle per spoken beat.
 d=ImageDraw.Draw(im);im.paste(logo,(78,105),logo);label(d,'@byrachitmishra',1000,140,25,PAPER,False,'rm')
 # Opening hook gets immediate visible headline; rest caption remains locked.
 if i==0:
  rect(d,(62,206,1018,339),DARK,24);wrap(d,p['hook'],540,223,870,54,True,PAPER)
 else:
  label(d,"RM  /  "+("THERE'S A REASON" if ID in (24,27) else "BEHIND THE BRAND"),80,245,27,MINT,True,'lm')
 rect(d,(64,1430,1016,1627),DARK,32);wrap(d,p['lines'][i],540,1462,885,58,True,PAPER)
 d.line((80,1660,1000,1660),fill=MID,width=5);d.line((80,1660,80+920*(n+1)/(DUR*FPS),1660),fill=MINT,width=5)
 return im
out=R/'new_media'/str(ID);out.mkdir(parents=True,exist_ok=True)
# Cover is a separate full-size still kept readable when cropped to profile center.
cover=frame(10)
cover.save(out/'reel-cover.jpg',quality=90,subsampling=0)
# Encode a fully rendered 24-second visual stream, not a slideshow.
proc=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-vf','fps=24','-c:v','libx264','-preset','veryfast','-tune','animation','-crf','25','-pix_fmt','yuv420p','-threads','3','-movflags','+faststart',str(out/'silent.mp4')],stdin=subprocess.PIPE)
for n in range(DUR*FPS):proc.stdin.write(frame(n).tobytes())
proc.stdin.close()
if proc.wait()!=0:raise RuntimeError('encode failed')
print(ID,'complete',flush=True)

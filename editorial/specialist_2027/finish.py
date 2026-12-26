from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageOps
import subprocess,json,time,sys
R=Path(__file__).resolve().parent
plan=json.loads((R/'plan.json').read_text())
music=next((R.parent/'cinematic-audio/music').glob('*.wav'))
fontpath='/usr/share/fonts/truetype/artifacts/inter/Inter_700Bold.ttf'
font=ImageFont.truetype(fontpath,82);sm=ImageFont.truetype(fontpath,29)
logo=Image.open(R/'assets/logo.png').convert('RGBA');logo.thumbnail((190,75))
covers={16:"Packaging before the label",11:"A good ad isn't a brand",20:"The three-second ad test",27:"Service versus experience",24:"Design for decisions"}
for p in plan:
 if len(sys.argv)>1 and str(p["id"]) not in sys.argv[1:]:continue
 id=p['id']; out=R/'new_media'/str(id); silent=out/'silent.mp4'
 for n in range(100):
  m=subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',silent],capture_output=True,text=True)
  if m.returncode==0 and float(m.stdout)>23.9:break
  time.sleep(2)
 else: raise RuntimeError(f'{id} not rendered')
 # Cover: centered subject/title for grid crop, true moving-video frame as source.
 seek='5.2' if id in (16,20,24,27) else '15'
 subprocess.run(['ffmpeg','-v','error','-y','-ss',seek,'-i',silent,'-frames:v','1',out/'cover-source.jpg'],check=True)
 source=Image.open(out/'cover-source.jpg').convert('RGB')
 cover=Image.new('RGB',(1080,1920),(22,24,26));d=ImageDraw.Draw(cover)
 crop=source.crop((70,350,1010,1350));crop=ImageOps.fit(crop,(920,700));cover.paste(crop,(80,460))
 cover.paste(logo,(80,352),logo);d.text((1000,390),'@byrachitmishra',font=sm,fill=(245,244,241),anchor='rm')
 d.rounded_rectangle((80,1100,1000,1440),radius=35,fill=(0,106,78))
 words=covers[id].split();lines=[];line=''
 for w in words:
  if d.textlength((line+' '+w).strip(),font=font)>815 and line:lines.append(line);line=w
  else:line=(line+' '+w).strip()
 lines.append(line)
 for i,l in enumerate(lines):d.text((130,1140+i*98),l,font=font,fill=(245,244,241))
 cover.save(out/'reel-cover.jpg',quality=88,subsampling=0)
 narr=list((R/'audio'/str(id)).glob('*.wav'))
 args=['ffmpeg','-v','error','-y','-i',silent]
 if narr:
  args+=['-i',narr[0],'-i',music,'-filter_complex','[1:a]highpass=f=80,acompressor=threshold=0.07:ratio=2:attack=10:release=110:makeup=1.3,volume=12dB,alimiter=limit=0.76:level=false[v];[2:a]volume=-6dB[m];[v][m]amix=inputs=2:normalize=0,alimiter=limit=0.84:level=false,afade=t=out:st=23.6:d=0.4[a]','-map','0:v','-map','[a]']
 else:
  args+=['-i',music,'-map','0:v','-map','1:a','-af','volume=3dB,alimiter=limit=0.84:level=false,afade=t=out:st=23.4:d=0.6']
 args+=['-t','24','-c:v','copy','-c:a','aac','-b:a','96k','-ar','48000','-movflags','+faststart+use_metadata_tags','-metadata','author=Rachit Mishra','-metadata','title='+p['hook'],out/'reel.mp4']
 subprocess.run([str(x) for x in args],check=True)
 subprocess.run(['ffmpeg','-v','error','-i',out/'reel.mp4','-f','null','-'],check=True)
 print(id,(out/'reel.mp4').stat().st_size,flush=True)

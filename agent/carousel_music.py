"""Free, music-bearing Instagram carousel preparation and release checks.

A carousel stays swipeable: each JPEG becomes a portrait video child with
embedded audio. This is not Instagram's native continuous music overlay.
Never run prepare on an already approved or previously reviewed asset.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import shutil
import subprocess
from pathlib import Path

from PIL import Image


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _tool(name):
    path = shutil.which(name)
    if not path:
        raise ValueError(f'{name} is required; withhold audio-unverified media')
    return path


def _run(args):
    return subprocess.run([str(x) for x in args], check=True, capture_output=True,
                          text=True, timeout=180).stdout


def _name(name, suffix):
    if not isinstance(name, str) or Path(name).name != name or not name.endswith(suffix):
        raise ValueError(f'Invalid {suffix} asset filename')
    return name


def video_names(post):
    """Required ordered, one-to-one videos for an explicitly music-enabled carousel."""
    names = post.get('carousel_videos')
    images = post.get('images')
    if not isinstance(images, list) or not isinstance(names, list) or not 2 <= len(names) <= 10:
        raise ValueError('Music-enabled carousel requires 2-10 video children')
    if len(names) != len(images) or len(set(names)) != len(names):
        raise ValueError('Each slide must have a distinct video child')
    for name in names:
        _name(name, '.mp4')
    for name in images:
        _name(name, '.jpg')
    if names != [Path(image).stem + '-music.mp4' for image in images]:
        raise ValueError('Video children must follow source slide order')
    return names


def check_video(path):
    """Validate decodability, H.264/AAC, aspect, duration and non-silent audio.
    This is a signal check, never proof that audio is music; require listening QA.
    """
    path = Path(path)
    meta = json.loads(_run([_tool('ffprobe'), '-v', 'error', '-show_streams',
                           '-show_format', '-of', 'json', path]))
    video = next((x for x in meta['streams'] if x['codec_type'] == 'video'), {})
    audio = next((x for x in meta['streams'] if x['codec_type'] == 'audio'), {})
    if (video.get('width'), video.get('height'), video.get('codec_name'),
            audio.get('codec_name')) != (1080, 1350, 'h264', 'aac'):
        raise ValueError(f'{path.name}: expected 1080x1350 H.264/AAC')
    duration = float(meta['format']['duration'])
    if not math.isfinite(duration) or not 3 <= duration <= 60:
        raise ValueError(f'{path.name}: expected 3–60 seconds')
    proc = subprocess.run([_tool('ffmpeg'), '-hide_banner', '-nostats', '-i', str(path),
                           '-map', '0:a:0', '-af', 'volumedetect', '-f', 'null', '-'],
                          capture_output=True, text=True, check=True, timeout=180)
    match = re.search(r'mean_volume:\s*(-?[\d.]+) dB', proc.stderr)
    if not match or float(match.group(1)) < -45:
        raise ValueError(f'{path.name}: audio missing or essentially silent')
    _run([_tool('ffmpeg'), '-v', 'error', '-xerror', '-i', path, '-f', 'null', '-'])


def validate_carousel(post, folder, *, require_listening=True):
    names = video_names(post)
    review = post.get('music_review')
    if not isinstance(review, dict):
        raise ValueError('Missing music provenance/review')
    for field in ('track', 'source', 'license', 'track_sha256'):
        if not isinstance(review.get(field), str) or not review[field].strip():
            raise ValueError(f'Missing music review field: {field}')
    if not re.fullmatch(r'[0-9a-f]{64}', review['track_sha256']):
        raise ValueError('Invalid track digest')
    if review.get('rights_verified') is not True:
        raise ValueError('Music rights not verified')
    if require_listening and (review.get('listened') is not True or
                              not str(review.get('listening_notes', '')).strip()):
        raise ValueError('Independent listening review required')
    attribution = review.get('attribution', '')
    if attribution and attribution not in post.get('caption', ''):
        raise ValueError('Required music attribution missing from caption')
    for name in names:
        check_video(Path(folder)/name)
    return names


def prepare(folder, track, source, license_text, attribution='', seconds=8):
    """Prepare fresh unreviewed media only; explicit rights confirmation required.
    Repeated track excerpt is intentional: each slide has its own audio.
    """
    folder, track = Path(folder), Path(track)
    post_path = folder/'post.json'
    post = json.loads(post_path.read_text(encoding='utf-8'))
    if post.get('format') != 'carousel' or post.get('status') != 'draft' or post.get('media_review'):
        raise ValueError('Prepare only a new, unapproved carousel draft')
    if any(part in {'approved','published','skipped'} for part in folder.resolve().parts):
        raise ValueError('Do not modify historical/approved media')
    if not 4 <= seconds <= 30 or not track.is_file() or not source.strip() or not license_text.strip():
        raise ValueError('Require local audio, source, license and 4–30 seconds')
    if post.get('carousel_videos'):
        raise ValueError('Already prepared; create a separately versioned review draft')
    images = post.get('images', [])
    if not 2 <= len(images) <= 10 or len(set(images)) != len(images):
        raise ValueError('Expected 2–10 unique slides')
    names = [Path(_name(image, '.jpg')).stem + '-music.mp4' for image in images]
    if any((folder/name).exists() for name in names):
        raise ValueError('Do not overwrite existing media')
    for image in images:
        with Image.open(folder/image) as im:
            if im.size != (1080,1350) or im.format != 'JPEG':
                raise ValueError('Expected original 1080x1350 JPEG slides')
    made = []
    try:
        for image, name in zip(images, names):
            output = folder/name
            made.append(output)
            _run([_tool('ffmpeg'), '-v','error','-nostdin','-n','-loop','1',
                  '-framerate','24','-i',folder/image,'-stream_loop','-1','-i',track,
                  '-map','0:v:0','-map','1:a:0','-t',str(seconds),
                  '-vf','format=yuv420p','-af',
                  f'loudnorm=I=-18:TP=-2:LRA=7,afade=t=in:d=0.25,afade=t=out:st={seconds-0.4}:d=0.4',
                  '-c:v','libx264','-preset','veryfast','-crf','21','-r','24',
                  '-pix_fmt','yuv420p','-c:a','aac','-ar','48000','-ac','2','-b:a','128k',
                  '-movflags','+faststart','-metadata','author=Rachit Mishra',output])
            check_video(output)
    except Exception:
        for path in made:
            path.unlink(missing_ok=True)
        raise
    post['carousel_videos'] = names
    post['music_review'] = {'track':track.name,'source':source,'license':license_text,
                            'track_sha256':digest(track),'attribution':attribution,
                            'rights_verified':True,'listened':False}
    if attribution and attribution not in post['caption']:
        post['caption'] += '\n\n' + attribution
    post_path.write_text(json.dumps(post,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Prepared video slides; listen to every actual clip before finalize. NOT approved.')


def finalize(folder, notes):
    """Operator attests actual listening; owner merge remains separate approval."""
    folder = Path(folder)
    post_path = folder/'post.json'
    post = json.loads(post_path.read_text(encoding='utf-8'))
    if post.get('status') != 'draft' or post.get('media_review') or not notes.strip():
        raise ValueError('Require unapproved draft and actual listening notes')
    if any(part in {'approved','published','skipped'} for part in folder.resolve().parts):
        raise ValueError('Do not modify historical/approved media')
    validate_carousel(post, folder, require_listening=False)
    post['music_review'].update(listened=True,listening_notes=notes.strip())
    post_path.write_text(json.dumps(post,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    names = ['post.json',*post['images'],*video_names(post)]
    manifest = {'files':{name:digest(folder/name) for name in names},'review_required':True,
                'voice':None,'music_delivery':'embedded video child audio'}
    (folder/'review_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    print('Ready for owner media review, NOT approved or published.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    prep=sub.add_parser('prepare');prep.add_argument('folder',type=Path);prep.add_argument('--track',type=Path,required=True)
    prep.add_argument('--source',required=True);prep.add_argument('--license',required=True)
    prep.add_argument('--attribution',default='');prep.add_argument('--seconds',type=int,default=8)
    prep.add_argument('--confirm-rights',action='store_true',required=True)
    done=sub.add_parser('finalize');done.add_argument('folder',type=Path);done.add_argument('--listened-and-notes',required=True)
    args=parser.parse_args()
    if args.command=='prepare':
        prepare(args.folder,args.track,args.source,args.license,args.attribution,args.seconds)
    else:
        finalize(args.folder,args.listened_and_notes)

"""Podcasting 2.0 episode files and accessible player controls."""
import hashlib
import json
import re
import subprocess
from html import escape, unescape
from pathlib import Path
import xml.etree.ElementTree as ET

NS = 'https://podcastindex.org/namespace/1.0'
ET.register_namespace('podcast', NS)
ROOT = Path('media')
CLOCK = r'(?:\d{2,}:)?[0-5]\d:[0-5]\d\.\d{3}'
TIME = re.compile(fr'({CLOCK})[ \t]+-->[ \t]+({CLOCK})(?:[ \t]+.*)?')
CHAPTER = re.compile(r'^\s*(?:[-*]\s+)?[\[(]?((?:\d+:)?\d{1,2}:[0-5]\d)[\])]?\s+(?:[-–—|:]\s*)?(.+)$')
HEADING = re.compile(r'(?im)^[ \t#*]*(?:full[ \t]+)?transcript[ \t:*]*$')

def timestamp(value):
    seconds=0
    for part in value.split(':'):
        seconds=seconds*60+float(part)
    return round(seconds,3)

def captions(raw, duration):
    text=raw.decode('utf-8-sig').replace('\r\n','\n').replace('\r','\n')
    blocks=re.split(r'\n[ \t]*\n+',text.strip())
    if not re.fullmatch(r'WEBVTT(?:[ \t].*)?',blocks[0].split('\n')[0]) or '-->' in blocks[0] or '\x00' in text:
        raise ValueError('Invalid WebVTT header')
    cues=[]
    for block in blocks[1:]:
        lines=block.splitlines()
        if not lines or re.match(r'^(?:NOTE|STYLE|REGION)(?:\s|$)',lines[0]): continue
        if '-->' not in lines[0]: lines.pop(0)
        match=TIME.fullmatch(lines.pop(0).strip()) if lines else None
        if not match or not lines or any('-->' in line for line in lines):
            raise ValueError('Malformed WebVTT cue')
        start,end=map(timestamp,match.groups())
        if not (0<=start<end<=duration+1) or (cues and start<cues[-1][0]):
            raise ValueError(f'Invalid WebVTT times {start} to {end} for {duration}s audio')
        body=' '.join(lines)
        body=re.sub(r'<v(?:\.[^\s>]+)*\s+([^>]+)>',r'\1: ',body)
        body=unescape(re.sub(r'<[^>]*>','',body)).strip()
        if not body: raise ValueError('Empty WebVTT cue')
        cues.append((start,end,body))
    if not cues: raise ValueError('Empty transcript')
    return cues

def chapter_table(notes):
    # A Google Docs chapter table exports as one line per cell.
    lines=notes.splitlines()
    for i,line in enumerate(lines):
        if line.strip().strip('#* ').casefold()!='chapters': continue
        if [l.strip().lower() for l in lines[i+1:i+4]]!=['timestamp','chapter title','description']: continue
        j=i+4
        triples=[]
        while j+2<len(lines) and re.fullmatch(r'(?:\d+:)?\d{1,2}:[0-5]\d',lines[j].strip()):
            triples.append(tuple(l.strip() for l in lines[j:j+3]))
            j+=3
        if triples:
            return triples,'\n'.join(lines[:i]+lines[j:])
    return [],notes

def note_chapters(notes):
    table,_=chapter_table(notes)
    if table:
        return [dict(startTime=timestamp(time),title=title) for time,title,_ in table]
    rows=[]
    active=False
    for line in notes.splitlines():
        if re.fullmatch(r'[\s#*]*(?:episode\s+)?chapters[\s:*]*',line,re.I):
            active=True
        elif active and line.strip():
            m=CHAPTER.match(line)
            if not m: break
            rows.append(dict(startTime=timestamp(m[1]),title=m[2].strip()))
    return rows

def chapters(audio,notes,duration):
    result=json.loads(subprocess.check_output(['ffprobe','-v','error','-f','mp3',
        '-show_entries','chapter=start_time:chapter_tags=title','-of','json',str(audio)]))
    rows=[dict(startTime=round(float(c['start_time']),3),title=c.get('tags',{}).get('title','').strip())
          for c in result.get('chapters',[])]
    if not rows: rows=note_chapters(notes)
    if not rows:
        # Transcript-based cut points for older episodes without embedded markers.
        source=Path('chapter_cues')/(audio.stem+'.json')
        if source.is_file():
            saved=json.loads(source.read_text(encoding='utf-8'))
            if hashlib.md5(audio.read_bytes()).hexdigest()==saved['audioMd5']:
                rows=saved['chapters']
    last=-1
    for row in rows:
        start=row['startTime']
        if not (last<start<duration and start>=0 and row['title']):
            raise ValueError('Invalid chapter metadata')
        last=start
    return rows

def media_path(key,ext):
    return ROOT/(key+'.'+ext)

def write_media(key, audio, notes, duration, raw):
    ROOT.mkdir(exist_ok=True)
    rows=chapters(audio,notes,duration)
    chapter_file=media_path(key,'chapters.json')
    if rows:
        chapter_file.write_text(json.dumps({'version':'1.2.0','chapters':rows},
            ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    else:
        chapter_file.unlink(missing_ok=True)
    vtt=media_path(key,'vtt')
    if raw is not None:
        cues=captions(raw,duration)
        vtt.write_bytes(raw)
        print(f'{key}: {len(cues)} WebVTT cues from {cues[0][0]} to {cues[-1][1]}s.')
    else:
        vtt.unlink(missing_ok=True)
    print(f'{key}: {len(rows)} chapter markers.')

def attach(ep,key,site):
    for ext,tag,mime in [('vtt','transcript','text/vtt'),('chapters.json','chapters','application/json+chapters')]:
        path=media_path(key,ext)
        if path.exists():
            node=ET.SubElement(ep,'{'+NS+'}'+tag,url=site+path.as_posix(),type=mime)
            if tag=='transcript':
                node.set('language','en')
                node.set('rel','captions')

def public_files(item,key,site):
    for tag,ext in [('transcript','vtt'),('chapters','chapters.json')]:
        el=item.find('{'+NS+'}'+tag)
        if el is None: continue
        path=media_path(key,ext)
        if el.get('url')!=site+path.as_posix() or not path.is_file() or path.is_symlink():
            raise ValueError('Invalid media link for '+key)
        yield path

def jump(start,label,end=None):
    sec=round(start)
    finish='' if end is None else f' data-end="{end}"'
    return (f'<button type="button" data-time="{start}"{finish}>'
            f'<time>{sec//60:02d}:{sec%60:02d}</time><span>{escape(label)}</span></button>')

def controls(key,item,render):
    raw=item.findtext('description','')
    sections=HEADING.split(raw,maxsplit=1)
    notes=sections[0].strip()
    vtt=media_path(key,'vtt')
    markers=media_path(key,'chapters.json')
    chapter_html=transcript=track=''
    if markers.exists():
        rows=json.loads(markers.read_text(encoding='utf-8'))['chapters']
        table,remaining=chapter_table(notes)
        if table and len(table)==len(rows) and all(abs(timestamp(t[0])-r['startTime'])<1 for t,r in zip(table,rows)):
            notes=remaining
            buttons=[jump(r['startTime'],t[1]+' — '+t[2]) for t,r in zip(table,rows)]
        else:
            buttons=[jump(r['startTime'],r['title']) for r in rows]
        chapter_html='<details open class="chapters"><summary>Chapters</summary>'+''.join(buttons)+'</details>'
        # Remove only duplicate lines from the web view. Preserve all original RSS notes.
        if note_chapters(notes):
            notes=re.sub(r'(?im)^[ \t#*]*(?:episode[ \t]+)?chapters[ \t:*]*\n(?:[ \t]*(?:[-*] )?[\[(]?\d{1,2}:\d{2}[^\n]*(?:\n|$))+','',notes)
    if vtt.exists():
        track=f'<track kind="captions" src="{vtt}" srclang="en" label="English">'
        cues=captions(vtt.read_bytes(),int(item.findtext('{http://www.itunes.com/dtds/podcast-1.0.dtd}duration'))+0.5)
        transcript=(f'<a href="{vtt}" download>Download WebVTT</a><div class="cues">'+
                    ''.join(jump(a,line,b) for a,b,line in cues)+'</div>')
    elif len(sections)>1:
        transcript=render(sections[1])
    if transcript:
        transcript='<details class="transcript"><summary>Transcript</summary>'+transcript+'</details>'
    return track,chapter_html,render(notes),transcript

"""Read one shared Drive folder, update a checkout and stage only public files."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import xml.etree.ElementTree as ET

from episode_media import public_files, write_media
from publish import SITE, apple, episode_date, update

API = "https://www.googleapis.com/drive/v3/files"
# Verify the designated folder without putting a private Drive URL in the public repo.
FOLDER_HASH = "2880231e091fcd9a11b4c76834c98f815bb476800476e99b1efb003a0c5b837c"
DOC = "application/vnd.google-apps.document"
PACIFIC = ZoneInfo("America/Los_Angeles")
PAIR = re.compile(r"(?i)^(?:deconstructed[ _-]brief|beyond[ _-]the[ _-]headlines)[ _-](\d{4})[-_](\d\d)[-_](\d\d)((?:[ _-][a-z0-9]+)*)$")
LIMIT = 95 * 1024 * 1024

def get(path="", limit=4_000_000, **params):
    url = API + path + '?' + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + os.environ["DRIVE_TOKEN"]})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as res:
                data = res.read(limit + 1)
            if len(data) > limit:
                raise ValueError("Drive response exceeds size limit")
            return data
        except urllib.error.HTTPError as exc:
            if exc.code not in (429,500,502,503,504) or attempt==3:
                raise RuntimeError(f"Drive API returned {exc.code}. Check API, folder sharing and permissions.") from None
        except (urllib.error.URLError, TimeoutError):
            if attempt==3:
                raise RuntimeError("Drive connection failed") from None
        time.sleep(2**attempt)

def listing(query):
    token = ''
    while True:
        result = json.loads(get(q=query+' and trashed = false', pageSize=1000,
            fields='nextPageToken,incompleteSearch,files(id,name,mimeType,md5Checksum,size,version)',
            **({'pageToken':token} if token else {})))
        if result.get('incompleteSearch'):
            raise RuntimeError('Drive returned a partial listing')
        yield from result.get('files', [])
        token = result.get('nextPageToken')
        if not token:
            return

def folder_files():
    roots = listing("mimeType = 'application/vnd.google-apps.folder'")
    folder = next((f['id'] for f in roots if hashlib.sha256(f['id'].encode()).hexdigest()==FOLDER_HASH),None)
    if not folder:
        raise RuntimeError("The service account cannot see the designated podcast folder")
    return list(listing(f"'{folder}' in parents"))

def pairs(files,today):
    groups = defaultdict(lambda: defaultdict(list))
    for f in files:
        name = f['name']
        stem, ext = os.path.splitext(name)
        if ext.lower()=='.vtt' and not f['mimeType'].startswith('application/vnd.google-apps.'):
            kind='captions'
        elif f['mimeType']==DOC:
            if ext.lower() not in ('.md','.txt'): stem=name
            kind='notes'
        elif ext.lower()=='.mp3' and f['mimeType'] in ('audio/mpeg','audio/mp3','application/octet-stream'):
            kind='audio'
        elif ext.lower() in ('.md','.txt') and not f['mimeType'].startswith('application/vnd.google-apps.'):
            kind='notes'
        else:
            continue
        m=PAIR.fullmatch(stem)
        if not m: continue
        suffix=re.sub(r'[ _-]','-',m[4].lower())
        if set(suffix.split('-')) & {'draft','test','private','unpublished','wip','temp','preview'}: continue
        key='-'.join(m.groups()[:3])+suffix
        try:
            day=episode_date(key)
        except ValueError:
            continue
        if day<=today:
            groups[key][kind].append((stem.casefold(),f))
    complete={}
    for key,g in groups.items():
        if len(g['audio'])!=1 or len(g['notes'])!=1 or g['audio'][0][0]!=g['notes'][0][0]:
            print(f'::warning::Skipped incomplete or ambiguous episode {key}')
            continue
        vtts=[f for name,f in g['captions'] if name==g['audio'][0][0]]
        if len(vtts)>1:
            raise ValueError('Ambiguous VTT files for '+key)
        complete[key]=(g['audio'][0][1],g['notes'][0][1],vtts[0] if vtts else None)
    return complete

def linked_sources(notes,markdown):
    """Restore links lost in the Google Docs plain-text export."""
    # Only restore explicit web links in the show notes. Ignore embedded images.
    main,*tail=re.split(r'(?im)(^[ \t#*]*(?:full[ \t]+)?transcript[ \t:*]*$)',notes,maxsplit=1)
    clean=lambda s: re.sub(r'[^a-z0-9]+','',s.casefold())
    lines=main.splitlines()
    extras=[]
    seen=set()
    for label,url in re.findall(r'(?<!!)\[([^\]\n]+)\]\(<?(https?://[^\s<>()]+)>?\)',markdown):
        url=url.replace('\\_','_')
        if url in seen or url in notes or not label: continue
        if urllib.parse.urlparse(url).hostname in ('www.google.com','google.com'):
            url=urllib.parse.parse_qs(urllib.parse.urlparse(url).query).get('q',[url])[0]
        if url in notes or not re.fullmatch(r'https?://[^\s<>"\\]+',url): continue
        seen.add(url)
        idx=next((i for i,l in enumerate(lines) if clean(l)==clean(label)),None)
        if idx is None:
            extras.append(re.sub(r'[*_\\]','',label)+' — '+url)
        else:
            lines[idx]+=' — '+url
    if not seen: return notes
    if extras: lines.extend(['','Source links',*extras])
    print(f'Restored {len(seen)} embedded source links.')
    return '\n'.join(lines).rstrip()+('\n\n'+''.join(tail) if tail else '')

def fetch_pair(pair, path):
    mp,doc,vtt=pair
    size=int(mp['size'])
    if not 0<size<=LIMIT: raise ValueError('Invalid MP3 size')
    data=get('/'+mp['id'],limit=size,alt='media')
    if len(data)!=size or hashlib.md5(data).hexdigest()!=mp['md5Checksum']:
        raise ValueError('Audio checksum mismatch')
    path.write_bytes(data)
    if doc['mimeType']==DOC:
        raw=get('/'+doc['id']+'/export',mimeType='text/plain')
    else:
        raw=get('/'+doc['id'],alt='media')
    notes='\n'.join(raw.decode('utf-8-sig').splitlines()).strip()
    if doc['mimeType']==DOC:
        # Docs adds asterisks and indentation for native list items in its text export.
        notes=re.sub(r'(?m)^[ \t]*\* [ \t]*', '', notes)
    if not notes or re.match(r'(?i)^(?:#+\s*)?(?:draft|private|unpublished)\b',notes):
        raise ValueError('Missing or unpublished notes')
    if len(notes.splitlines())<2:
        raise ValueError('Expected a title and show notes')
    if doc['mimeType']==DOC:
        markdown=get('/'+doc['id']+'/export',mimeType='text/markdown').decode('utf-8-sig')
        notes=linked_sources(notes,markdown)
    raw_vtt=None
    if vtt is not None:
        raw_vtt=get('/'+vtt['id'],alt='media')
        if len(raw_vtt)!=int(vtt['size']) or hashlib.md5(raw_vtt).hexdigest()!=vtt['md5Checksum']:
            raise ValueError('WebVTT checksum mismatch')
    return notes,raw_vtt

def seconds(path):
    duration=subprocess.check_output(['ffprobe','-v','error','-f','mp3','-show_entries',
        'format=duration','-of','csv=p=0',str(path)],text=True)
    subprocess.run(['ffmpeg','-nostdin','-v','error','-xerror','-f','mp3','-i',str(path),
        '-map','0:a:0','-f','null','-'],check=True)
    return float(duration)

def validate():
    items=ET.parse('feed.xml').findall('channel/item')
    if not 1<=len(items)<=10: raise ValueError('Invalid feed size')
    html=Path('index.html').read_text(encoding='utf-8')
    seen=set()
    ids={}
    for item in items:
        enc=item.find('enclosure')
        url=enc.attrib['url']
        key=url.removeprefix(SITE).removesuffix('.mp3')
        episode_date(key)
        guid=item.findtext('guid')
        path=Path(key+'.mp3')
        if (key in ids or not guid or guid in seen or url!=SITE+path.name or path.is_symlink()
                or enc.get('type')!='audio/mpeg' or int(enc.get('length'))!=path.stat().st_size
                or int(item.findtext(apple('duration')))<=0 or not item.findtext('description')
                or f'src="{path.name}"' not in html or not item.findtext('pubDate')):
            raise ValueError('Episode validation failed')
        ids[key]=(guid,item.findtext('pubDate'))
        seen.add(guid)
    return ids

def sync():
    before=validate()
    now=datetime.now(PACIFIC)
    files=folder_files()
    ready=pairs(files,now.date())
    if not ready: raise RuntimeError('No complete episode pairs accessible')
    # Include every title on the cutoff date. publish.update ranks by publication time.
    days=sorted((k[:10] for k in set(before)|set(ready)), reverse=True)
    cutoff=days[min(9,len(days)-1)]
    with tempfile.TemporaryDirectory() as tmp:
        for key in sorted(k for k in ready if k[:10]>=cutoff):
            path=Path(tmp)/(key+'.mp3')
            notes,raw_vtt=fetch_pair(ready[key],path)
            duration=seconds(path)
            print(f'Checked {key}, {duration}s, Drive checksum and MP3 decode passed.')
            write_media(key,path,notes,duration,raw_vtt)
            update(key,path,notes,round(duration),now)
    versions=lambda fs: sorted((f['id'],f.get('version')) for f in fs)
    if versions(files)!=versions(folder_files()):
        raise RuntimeError('Drive changed during the run. Retry to publish a consistent snapshot.')
    after=validate()
    for path in Path('media').glob('*'):
        if path.name.endswith(('.vtt','.chapters.json')) and path.name.split('.')[0] not in after:
            episode_date(path.name.split('.')[0])
            path.unlink()
    for key in before.keys() & after.keys():
        if before[key]!=after[key]: raise ValueError('Unexpected ID or publication date change')
    if before.keys()-after.keys() and len(after)!=10:
        raise ValueError('Unexpected removal')
    print(f'Validated {len(after)} published episode(s).')

def stage():
    keys=validate()
    dest=Path('_site')
    dest.mkdir(exist_ok=True)
    (dest/'media').mkdir(exist_ok=True)
    for item,key in zip(ET.parse('feed.xml').findall('channel/item'),keys):
        for file in public_files(item,key,SITE):
            shutil.copyfile(file,dest/file)
    for name in ['player.js','index.html','style.css','cover.jpg','feed.xml']+[k+'.mp3' for k in keys]:
        shutil.copyfile(name,dest/name)

if __name__=='__main__':
    if os.getenv('DRIVE_TOKEN'):
        sync()
    elif os.getenv('GITHUB_EVENT_NAME')!='push':
        raise RuntimeError('Missing read-only Drive token')
    stage()

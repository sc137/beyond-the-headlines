"""Update the existing public feed from one complete dated pair. Python 3.10+."""
from datetime import date, datetime
from email.utils import format_datetime, parsedate_to_datetime
from html import escape
from pathlib import Path
import argparse, re, shutil, uuid
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo
from episode_media import NS, attach, controls, media_path

SITE = "https://sc137.github.io/beyond-the-headlines/"
TITLE = "Beyond the Headlines"
AUTHOR = "Automated AI Workflow managed by Sable Cantus"
OWNER_NAME = "Sable Cantus"
OWNER_EMAIL = "claps.reddy-22@icloud.com"
# Assigned once from the original feed URL. Keep this ID even if hosting changes.
SHOW_GUID = "4a004a5c-fc34-547a-bfe7-b30d29542df1"
INTRO = ("How does the same story look across different news outlets? Beyond the Headlines "
         "compares coverage, traces the history behind each debate, and links to the reporting "
         "so you can draw your own conclusions. "
         "This podcast is created by AI and managed by Sable.")
IT = "http://www.itunes.com/dtds/podcast-1.0.dtd"
ATOM = "http://www.w3.org/2005/Atom"
CONTENT = "http://purl.org/rss/1.0/modules/content/"
for name, uri in [('itunes', IT), ('atom', ATOM), ('content', CONTENT)]:
    ET.register_namespace(name, uri)
def add(parent, name, text=None, **attrs):
    node = ET.SubElement(parent, name, attrs)
    node.text = text
    return node
def apple(name):
    return '{' + IT + '}' + name
def notes_html(notes):
    parts = []
    lines = [s.strip() for s in notes.splitlines() if s.strip()]
    in_transcript = False
    for i, line in enumerate(lines):
        marked = re.match(r'^#{1,6}\s+', line)
        if marked:
            line = line[marked.end():]
        label = line.strip('*: ').casefold()
        following = lines[i+1] if i+1 < len(lines) else ''
        section = label in {'chapters', 'episode chapters', 'cross-story threads this week',
                            'story breakdowns', 'full transcript', 'transcript', 'source links'}
        story = (len(line) <= 200 and 'https://' not in line and 'http://' not in line
                 and re.match(r'^(?:the )?competing frames?:', following, re.I))
        heading = not in_transcript and (marked or section or story or re.match(r'^\d+[.)] ', line))
        if label in {'transcript', 'full transcript'}:
            in_transcript = True
        if heading:
            parts.append('<h3><strong>' + escape(line.strip('*') if section else line, quote=False)
                         + '</strong></h3>')
            continue
        line = escape(line, quote=False)
        line = re.sub(r'https?://[^\s<>"]+', lambda m: '<a href="' + m[0] + '">' + m[0] + '</a>', line)
        line = re.sub(r'^([^<:]{1,40}:)(?= |$)', r'<strong>\1</strong>', line)
        parts.append(f'<p>{line}</p>')
    return '\n'.join(parts)

def channel():
    rss = ET.Element('rss', version='2.0')
    c = add(rss, 'channel')
    add(c,'title',TITLE)
    add(c,'link',SITE)
    add(c,'{'+ATOM+'}link', href=SITE+'feed.xml', rel='self', type='application/rss+xml')
    add(c,'description',INTRO)
    add(c,'language','en-US')
    add(c,apple('author'),AUTHOR)
    owner = add(c,apple('owner'))
    add(owner,apple('name'),OWNER_NAME)
    add(owner,apple('email'),OWNER_EMAIL)
    add(c,'{'+NS+'}guid',SHOW_GUID)
    add(c,apple('type'),'episodic')
    add(c,apple('explicit'),'false')
    add(c,apple('image'),href=SITE+'cover.jpg')
    category = add(c,apple('category'))
    category.set('text','News')
    add(category,apple('category')).set('text','News Commentary')
    img=add(c,'image')
    add(img,'url',SITE+'cover.jpg')
    add(img,'title',TITLE)
    add(img,'link',SITE)
    return rss,c

def episode_date(key):
    if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}(?:-[a-z0-9]+)*',key):
        raise ValueError("Expected YYYY-MM-DD with optional bonus slug")
    return date.fromisoformat(key[:10])

def page(items):
    cards = []
    for key, item in items:
        seconds = int(item.findtext(apple('duration')))
        stamp = escape(item.findtext('title').removeprefix(TITLE+' — '))
        track,chapter_html,web_notes,transcript=controls(key,item,notes_html)
        cards.append(f'''<article id="episode-{key}">
<header><h2>{stamp}</h2><span>{seconds//60}:{seconds%60:02d}</span></header>
<audio controls preload="none" aria-label="Play {stamp}" src="{key}.mp3">{track}</audio>
<a href="{key}.mp3" download>Download MP3</a>
{chapter_html}
<details{' open' if not cards else ''}><summary>Show notes</summary>
{web_notes}</details>
{transcript}</article>''')
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{TITLE} | AI Tools managed by Sable Cantus</title><meta name="description" content="{escape(INTRO)}">
<link rel="alternate" type="application/rss+xml" href="feed.xml" title="{TITLE}">
<link rel="icon" href="cover.jpg"><link rel="stylesheet" href="style.css"><script defer src="player.js"></script></head>
<body><main><section><img src="cover.jpg" width="640" height="640" alt="Robot journalist at a newsroom microphone">
<div><small>NEWS COMMENTARY</small><h1>{TITLE}</h1>
<strong>{AUTHOR}</strong><p>{INTRO}</p>
<a class="rss" href="feed.xml">Subscribe via RSS</a><p class="schedule">Sundays and Thursdays</p></div></section>
{chr(10).join(cards)}</main></body></html>\n'''

def public_notes(body):
    """Keep voice model labels out of credits without editing spoken dialogue."""
    parts=re.split(r'(?im)(^[ \t#*]*(?:full[ \t]+)?transcript[ \t:*]*$)',body,maxsplit=1)
    def hosts(match):
        return re.sub(r'(?i)\b(Marcus|David)\s*\([^()\n]+\)',r'\1',match[0])
    parts[0]=re.sub(r'(?im)^[ \t*#]*(?:co-?)?hosts?\s*:[^\n]*',hosts,parts[0])
    parts[0]=parts[0].replace('—Orus for Marcus and Charon for David—',' ')
    return ''.join(parts)

def update(key, audio, notes, duration, now):
    day = episode_date(key)
    assert day <= now.date()
    notes = notes.replace('\v','\n').replace('\f','\n')
    assert 0 < duration and 0 < audio.stat().st_size < 100*1024*1024
    body = re.sub(r'^(?:#+\s*)?The Deconstructed Brief(?=\s*[-—–]|$)', TITLE, notes.strip(), count=1, flags=re.I)
    body=public_notes(body)
    if not body: raise ValueError("Empty notes")
    feed = Path('feed.xml')
    old = ET.parse(feed).find('channel') if feed.exists() else ET.Element('channel')
    current = {i.find('enclosure').get('url').split('/')[-1][:-4]:i for i in old.findall('item')}
    assert len(current)==len(old.findall('item'))
    for k,i in current.items():
        episode_date(k)
        assert i.find('enclosure').get('url')==SITE+k+'.mp3'
    entries = dict(current)
    ep = ET.Element('item')
    label = TITLE + ' — ' + day.strftime('%B %d, %Y').replace(' 0',' ')
    bonus = len(key) > 10
    heading = body.splitlines()[0].strip().lstrip('# ').removeprefix(TITLE+' — ')
    if bonus:
        label = TITLE + ' — ' + heading
    elif re.match(r'bonus\b',heading,re.I):
        raise ValueError("Use a unique date-plus-slug key for a bonus episode")
    add(ep,'title',label)
    add(ep,'link', SITE+'#episode-'+key)
    guid = current[key].findtext('guid') if key in current else str(uuid.uuid5(uuid.NAMESPACE_URL,SITE+key))
    add(ep,'guid',guid,isPermaLink='false')
    published = current[key].findtext('pubDate') if key in current else format_datetime(now if day==now.date() else datetime.combine(day,datetime.min.time(),tzinfo=now.tzinfo).replace(hour=13))
    add(ep,'pubDate',published)
    add(ep,'description',body)
    add(ep,'{'+CONTENT+'}encoded',notes_html(body))
    add(ep,'enclosure',url=SITE+key+'.mp3',length=str(audio.stat().st_size),type='audio/mpeg')
    add(ep,apple('duration'),str(duration))
    add(ep,apple('explicit'),'false')
    add(ep,apple('episodeType'),'bonus' if bonus else 'full')
    attach(ep,key,SITE)
    entries[key] = ep
    keep = sorted(entries,key=lambda k: (parsedate_to_datetime(entries[k].findtext('pubDate')),k),reverse=True)[:10]
    if key not in keep: return
    rss,c = channel()
    c.extend(entries[k] for k in keep)
    ET.indent(rss)
    xml = ET.tostring(rss, encoding='utf-8',xml_declaration=True)+b'\n'
    ET.fromstring(xml)
    html = page([(k,entries[k]) for k in keep])
    dest = Path(key+'.mp3')
    if audio.resolve()!=dest.resolve(): shutil.copyfile(audio,dest)
    feed.write_bytes(xml)
    Path('index.html').write_text(html, encoding='utf-8')
    for expired in sorted(set(current)-set(keep)):
        print('Remove from published files:',expired+'.mp3')
        Path(expired+'.mp3').unlink(missing_ok=True)
        for ext in ('vtt','chapters.json'): media_path(expired,ext).unlink(missing_ok=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('day',help='YYYY-MM-DD for regular episodes or YYYY-MM-DD-slug for bonuses')
    p.add_argument('mp3',type=Path)
    p.add_argument('notes',type=Path)
    p.add_argument('seconds',type=int)
    args=p.parse_args()
    update(args.day,args.mp3,args.notes.read_text(encoding='utf-8-sig'),args.seconds,datetime.now(ZoneInfo('America/Los_Angeles')))

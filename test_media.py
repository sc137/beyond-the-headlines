import unittest
from datetime import date
from episode_media import captions, note_chapters
from sync_drive import pairs

class MediaTests(unittest.TestCase):
    def test_cues(self):
        raw=b'WEBVTT\n\n1\n00:00:00.000 --> 00:00:01.200\n<v David>Sample &amp; test</v>\n'
        self.assertEqual(captions(raw,2),[(0.0,1.2,'David: Sample & test')])
        for broken in (b'Not WebVTT',raw.replace(b'01.200',b'15.000'),raw.replace(b'-->',b'->')):
            with self.assertRaises(ValueError): captions(broken,2)

    def test_chapters(self):
        rows=note_chapters("Chapters\n00:00 — Opening\n01:05 — Next\nFull Transcript\n00:05 — Speech")
        self.assertEqual(rows,[{'startTime':0,'title':'Opening'},{'startTime':65,'title':'Next'}])
        self.assertEqual(note_chapters('Full Transcript\n01:00 — Something'),[])

    def test_pairing(self):
        stem='deconstructed_brief_2026_12_14'
        files=[dict(name=stem+suf+ext,mimeType=mime) for suf in ('','_how_its_made')
               for ext,mime in [('.mp3','audio/mpeg'),('.md','text/plain')]]
        vtt=dict(name=stem+'_how_its_made.vtt',mimeType='text/vtt')
        found=pairs(files+[vtt],date(2026,12,14))
        self.assertIsNone(found['2026-12-14'][2])
        self.assertEqual(found['2026-12-14-how-its-made'][2],vtt)
        with self.assertRaises(ValueError): pairs(files+[vtt,vtt],date(2026,12,14))

    def test_table(self):
        notes='Chapters\nTimestamp\n\tChapter Title\n\tDescription\n\t00:00\n\tOpening\n\tIntro\n\t01:12\n\tNext story\n\tMore'
        self.assertEqual(note_chapters(notes)[1]['startTime'],72)

    def test_links(self):
        from sync_drive import linked_sources
        self.assertEqual(linked_sources('News\nFull Transcript\nHi','[News](https://example.com/a)'),
                         'News — https://example.com/a\n\nFull Transcript\nHi')

    def test_player_order(self):
        from publish import page, ET
        from pathlib import Path
        items=ET.parse('feed.xml').findall('channel/item')
        entries=[(i.find('enclosure').get('url').split('/')[-1][:-4],i) for i in items]
        for html in (page(entries),Path('index.html').read_text(encoding='utf-8')):
            for article in html.split('<article ')[1:]:
                notes=article.index('<summary>Show notes</summary>')
                chapters=article.find('<summary>Chapters</summary>')
                transcript=article.find('<summary>Transcript</summary>')
                self.assertLess(chapters,notes)
                if transcript!=-1: self.assertGreater(transcript,notes)

    def test_credits(self):
        from publish import public_notes
        notes="Hosts: Marcus (Orus) & David (Charon)\nFull Transcript\nDavid: My voice is Charon."
        self.assertEqual(public_notes(notes),"Hosts: Marcus & David\nFull Transcript\nDavid: My voice is Charon.")

    def test_show_metadata(self):
        import uuid
        import xml.etree.ElementTree as ET
        from publish import channel, apple, OWNER_NAME, OWNER_EMAIL
        from episode_media import NS
        # The original feed URL stays fixed for the lifetime of the show.
        expected = uuid.uuid5(uuid.UUID('ead4c236-bf58-58c6-a2c6-a6b28d128cb6'),
                              'sc137.github.io/beyond-the-headlines/feed.xml')
        for show in (channel()[1], ET.parse('feed.xml').find('channel')):
            owner, = show.findall(apple('owner'))
            self.assertEqual(owner.findtext(apple('name')), OWNER_NAME)
            self.assertEqual(owner.findtext(apple('email')), OWNER_EMAIL)
            guid, = show.findall('{'+NS+'}guid')
            self.assertEqual(guid.text, str(expected))

    def test_show_note_headings(self):
        from publish import notes_html
        rendered = notes_html("Cross-Story Threads This Week\nStory Breakdowns\n"
                              "Trade: A & B\n\nCompeting frames: Text\n"
                              "## Context <today>\n1. A numbered story\n"
                              "Full Transcript\nMarcus: Hi\n2. Spoken words")
        for heading in ['Cross-Story Threads This Week', 'Story Breakdowns',
                        'Trade: A &amp; B', 'Context &lt;today&gt;', '1. A numbered story',
                        'Full Transcript']:
            self.assertIn('<h3><strong>'+heading+'</strong></h3>', rendered)
        self.assertIn('<p><strong>Competing frames:</strong> Text</p>', rendered)
        self.assertIn('<p>2. Spoken words</p>', rendered)

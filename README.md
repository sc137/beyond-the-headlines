# Beyond the Headlines

News commentary by Sable Cantus with AI Assistance, published Sundays and Thursdays.

[Listen and read the complete notes](https://sc137.github.io/beyond-the-headlines/) · [Subscribe via RSS](https://sc137.github.io/beyond-the-headlines/feed.xml)

The feed and website carry the ten most recent episodes. Older episodes can remain in Git history.

## Updating an episode

From a staging copy with the current feed, run `python3 publish.py YYYY-MM-DD input.mp3 notes.txt DURATION_IN_SECONDS` with the actual episode date, original MP3, complete UTF-8 notes and rounded runtime. Use an input path outside the publication directory. Review the changes before publishing. Commit the new or updated dated audio, feed.xml and index.html together, removing only dated MP3s that have rolled out of the feed. The publication date and GUID stay fixed on revisions.

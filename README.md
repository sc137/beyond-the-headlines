# Beyond the Headlines

Automated AI Workflow managed by Sable Cantus

[Listen and read the complete notes](https://sc137.github.io/beyond-the-headlines/) · [Subscribe via RSS](https://sc137.github.io/beyond-the-headlines/feed.xml) · [Publish or check a run](https://github.com/sc137/beyond-the-headlines/actions/workflows/publish.yml)

## Publishing

Add one completed MP3 and its matching Google Doc, Markdown or plain text notes to the designated Drive folder. Use a title on the first line, then the full notes. An example regular pair is `deconstructed_brief_2026_12_14.mp3` and `deconstructed_brief_2026_12_14.md`. The prefix `beyond_the_headlines` works too. Keep drafts outside the folder. Each complete eligible pair is public on the next run.

For a bonus episode, append the same distinctive suffix to all filenames, such as `_how_its_made`. Keep the date and suffix unchanged when correcting an episode. They determine its public URL and permanent ID.

GitHub Actions checks Sundays and Thursdays at 9:57 AM Los Angeles time. At 10:15 AM Pacific, ChatGPT Cloud checks for a missing episode and can request a backup sync by updating `.github/podcast-request.txt` on main with the Pacific date if no publisher is active. GitHub Actions handles the import and deployment. Ordinary website pushes only deploy the checked-in files. For a bonus, late upload or correction, open the workflow above and select **Run workflow** on **main**. A run may start late. Check the run log for errors and skipped pairs. The two jobs check Drive and publish the website. If deployment fails after a commit, rerun the workflow.

Use `## Heading` on its own line for custom show note headings. The publisher also recognizes standard sections, numbered stories and titles followed by “Competing frames:”. Bold headings appear on the website and in the HTML feed content where supported.

## Chapters and transcripts

Add an English WebVTT transcript with the same base filename, for example `deconstructed_brief_2026_12_14.vtt`. It can arrive with the episode or later. The next sync checks its checksum, cue times and format before publishing the original file. A duplicate match or invalid file stops the import before the public commit. Keep published VTT files in Drive to keep them linked. A missing VTT does not prevent a new MP3 and notes from publishing.

The publisher reads chapter markers from the MP3. If the audio has no markers, use a standalone **Chapters** heading in the notes and one timestamp and title per line. For example, use `00:00 — Introduction` followed by `01:15 — Second topic`. Only use times from the recording. A **Full Transcript** heading can separate a written transcript from the notes. The RSS feed keeps the complete notes. On the website, listeners can select a chapter or a transcript line to play from that time.

The feed links the WebVTT and chapter JSON files through Podcasting 2.0. They rotate off the site with their episode. The files in `media/` are generated automatically.

## Access and retention

GitHub uses short-lived Google credentials to read the shared podcast folder. No private key is needed. The trust rule depends on the repository, owner, main branch and workflow path. Adjust it before moving or renaming the workflow. The reader needs Viewer access to the designated folder. Changing folders also requires updating the folder ID digest in sync_drive.py.

The latest ten episodes appear on the website, in the feed and in the current checkout. Earlier files remain in Git history. Drive originals are never changed. Removing a source file alone does not retract an episode. Only public site files are deployed. Changes to site files pushed to main also trigger a deployment without importing Drive content.

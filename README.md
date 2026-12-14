# Beyond the Headlines

Automated AI Workflow managed by Sable Cantus

[Listen and read the complete notes](https://sc137.github.io/beyond-the-headlines/) · [Subscribe via RSS](https://sc137.github.io/beyond-the-headlines/feed.xml) · [Publish or check a run](https://github.com/sc137/beyond-the-headlines/actions/workflows/publish.yml)

## Publishing

Add one completed MP3 and its matching Google Doc, Markdown or plain text notes to the designated Drive folder. Use a title on the first line, then the full notes. An example regular pair is `deconstructed_brief_2026_12_14.mp3` and `deconstructed_brief_2026_12_14.md`. The prefix `beyond_the_headlines` works too. Keep drafts outside the folder. Each complete eligible pair is public on the next run.

For a bonus episode, append the same distinctive suffix to both filenames, such as `_how_its_made`. Keep the date and suffix unchanged when correcting an episode. They determine its public URL and permanent ID.

GitHub Actions checks Sundays and Thursdays at 1 PM Los Angeles time. For a bonus, late upload or correction, open the workflow above and select **Run workflow** on **main**. A run may start late. Check the run log for errors and skipped pairs. The two jobs check Drive and publish the website. If deployment fails after a commit, rerun the workflow.

## Access and retention

GitHub uses short-lived Google credentials to read the shared podcast folder. No private key is needed. The trust rule depends on the repository, owner, main branch and workflow path. Adjust it before moving or renaming the workflow. The reader needs Viewer access to the designated folder. Changing folders also requires updating the folder ID digest in sync_drive.py.

The latest ten episodes appear on the website, in the feed and in the current checkout. Earlier files remain in Git history. Drive originals are never changed. Removing a source file alone does not retract an episode. Only public site files are deployed. Changes to site files pushed to main also trigger a deployment without importing Drive content.

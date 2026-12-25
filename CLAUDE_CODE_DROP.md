# How Claude Code hands off a finished episode

Paste this into the stickman project's CLAUDE.md so every episode is dropped the same way.

---

## Publishing hand-off (only after the user has LOCKED the episode)

When the user has locked the full video, Short and thumbnail:

1. Create a folder: `H:\My Drive\stickman-channel-uploads\<episode-slug>\`
   (slug = lowercase-with-dashes, e.g. `desktop-returns`). Never reuse a slug.
2. Copy in the three LOCKED files unchanged (don't rename, re-encode or edit them).
3. Write `upload.json` LAST, following `schema/upload.example.json` in cbms26/yt-auto-uploader:
   - `ready: true` only when all three files are fully copied
   - `made_for_kids`: ask the user every time, never guess
   - full video: title (under 60 chars, curiosity + searchable), description with a 2-line hook,
     short summary, chapters starting `0:00`, 3-5 hashtags; 10 tags; a pinned comment that asks a question
   - Short: title under 50 chars, 1-line description pointing to the full story + `#Shorts` + 3-4 hashtags;
     pinned comment that points to the full video
   - no `<` or `>` characters anywhere in titles/descriptions
   - `schedule.full_local`: `"auto"` (next 10:00 Brisbane slot at least 4 days after the last episode) unless the user picks a time
   - `credit_line`: keep the ElevenLabs line if any ElevenLabs audio is used
4. Tell the user the episode is queued. The uploader picks it up within 30 minutes.

Don't drop anything that isn't locked; Drive syncs files as soon as they land.

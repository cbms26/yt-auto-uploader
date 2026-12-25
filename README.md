# yt-auto-uploader

Free auto-uploader for the CBMS works YouTube channel.

**Flow:** Claude Code drops a locked episode into Google Drive → GitHub Actions (every 30 min) uploads
the full video + Short with all details → schedules both at the best time → sets thumbnail + playlist →
posts comments when public → opens an issue with the 3 Studio-only steps.

| What | Automated? |
|---|---|
| Upload full video + Short | ✅ |
| Title, description (+ chapters, credit line), tags, category, language | ✅ |
| Made for kids, AI label | ✅ (from upload.json) |
| Schedule: full 10:00 Brisbane, Short +2.5 h, 4 days between episodes (`EPISODE_GAP_DAYS`) | ✅ |
| Thumbnail, playlist | ✅ |
| Short description links to the full video | ✅ |
| Comments posted when public | ✅ |
| Pin comment, end screen, Short's Related video | ❌ API can't. Issue reminds you (2 min) |

**Until the YouTube API audit is approved**, uploads are locked private by YouTube, so keep
`AUDIT_APPROVED=false` and use the Claude chat flow for real uploads.

- Setup: [SETUP.md](SETUP.md)
- Audit draft: [AUDIT_FORM_DRAFT.md](AUDIT_FORM_DRAFT.md)
- Claude Code hand-off rules: [CLAUDE_CODE_DROP.md](CLAUDE_CODE_DROP.md)
- upload.json example: [schema/upload.example.json](schema/upload.example.json)

# YouTube API Services audit form: draft answers

Form: https://support.google.com/youtube/contact/yt_api_form
Choose: **"I want to complete a compliance audit"** (we're not asking for extra quota).

Review everything, fix anything wrong, then submit it yourself (it's your account and your declaration).
Fill these in after setup: `<PROJECT_NUMBER>`, `<PROJECT_ID>`, your email.

---

**Organisation / applicant name:** Ngawang Tenzin (individual creator)
**Organisation website:** https://www.youtube.com/@cbms-works
**Contact email:** <your Gmail>
**Country:** Australia

**API client name:** CBMS works Uploader
**Google Cloud project number:** <PROJECT_NUMBER>
**Project ID:** <PROJECT_ID>
**Client type:** Server-side script run on a schedule (GitHub Actions), single user
**Link to API client / homepage:** https://cbms26.github.io/yt-auto-uploader/
**Privacy policy URL:** https://cbms26.github.io/yt-auto-uploader/privacy.html
**Terms of Service URL:** https://www.youtube.com/t/terms (tool has no separate users)

**Who uses the API client?**
Only me, the owner of the CBMS works channel. It is not offered to anyone else.

**Describe how your API client uses YouTube API Services:**
I make animated stickman episodes. When an episode is finished, I put the full video, a Short,
a thumbnail and an upload.json file (title, description, tags, audience, schedule) into my own
Google Drive folder. Every 30 minutes a script checks that folder and, for each new episode:
- uploads the full video and the Short to my own channel with videos.insert, as private with a publishAt schedule
- sets the custom thumbnail with thumbnails.set
- adds the full video to my "Stickman Episodes" playlist with playlists.list/insert and playlistItems.insert
- once a video is public, posts one comment from me on my own video with commentThreads.insert
- reads video status with videos.list to know when it's public
It never touches other channels, never reads or stores viewer data, and every upload has a title,
description and privacy setting I wrote myself.

**API methods used:** videos.insert, videos.list, thumbnails.set, playlists.list, playlists.insert,
playlistItems.insert, commentThreads.insert

**OAuth scopes:** youtube.upload, youtube.force-ssl, drive.readonly (Drive only to read my own upload folder)

**Expected daily quota usage:** Low. About 2 uploads per episode, 1 to 3 episodes per week.
Default quota is enough; no increase requested.

**Data storage:** Only my own video IDs, publish times and comment IDs, in my GitHub repo,
to avoid uploading twice. Tokens are stored as encrypted GitHub Actions secrets. No YouTube data
is shared with anyone.

**Demo / screencast (if asked):** Record 2-3 minutes showing: the Drive folder with an episode
and upload.json, the GitHub Actions run log, then the private scheduled videos in YouTube Studio
with the right title, description, thumbnail and playlist.

**Monetisation:** The tool itself isn't sold or monetised.

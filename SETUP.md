# Setup (one time, about 20 minutes)

You do these steps because they need your Google and GitHub logins.

## 1. Google Cloud project
1. Go to https://console.cloud.google.com and sign in with the Google account that owns **CBMS works**.
2. Top bar > project picker > **New project**. Name: `cbms-yt-uploader`. Create, then select it.
3. **APIs & Services > Library**: enable **YouTube Data API v3** and **Google Drive API**.

## 2. OAuth consent screen (Google Auth Platform)
1. **APIs & Services > OAuth consent screen** > Get started.
2. App name: `CBMS works Uploader`. Support email: your Gmail. Audience: **External**.
3. App homepage: `https://cbms26.github.io/yt-auto-uploader/`
   Privacy policy: `https://cbms26.github.io/yt-auto-uploader/privacy.html`
4. **Data access > Add scopes**: `youtube.upload`, `youtube.force-ssl`, `drive.readonly`.
5. **Audience > Publish app** (status "In production").
   Important: in "Testing" status the login expires every 7 days and the bot stops.
   Google will show an "unverified app" warning when you log in; that's fine for your own account.

## 3. OAuth client
1. **Clients > Create client** > Application type **Desktop app** > name `uploader-desktop`.
2. Download the JSON. Keep it out of the repo (it's in `.gitignore`).

## 4. Get the refresh tokens (on your PC) - two sign-ins
A YouTube brand account has no Google Drive, so YouTube and Drive are signed in separately.
```
pip install google-auth-oauthlib
python uploader/get_token.py youtube C:\path\to\client_secret_xxx.json
```
Pick **WC26 Predicted** (CBMS works' brand account), click Advanced > Go to app, allow.
```
python uploader/get_token.py drive C:\path\to\client_secret_xxx.json
```
Pick your **personal account** (owner of the Drive folder), allow.

## 5. Drive folder ID
Open `stickman-channel-uploads` in drive.google.com. The ID is the last part of the URL:
`https://drive.google.com/drive/folders/<THIS_PART>`

## 6. GitHub secrets and variable
Repo > **Settings > Secrets and variables > Actions**:
- Secrets: `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN`, `DRIVE_REFRESH_TOKEN`, `DRIVE_FOLDER_ID`
- Variables tab: `AUDIT_APPROVED` = `false` (change to `true` once YouTube approves the audit)

## 7. GitHub Pages (privacy page for the audit)
Repo > **Settings > Pages** > Source: *Deploy from a branch* > `main` / `/docs`.

## 8. Test
Actions tab > **YouTube auto-upload** > **Run workflow**.
With `AUDIT_APPROVED=false` it uploads as a private test (YouTube locks it private until the audit passes).
Delete the test videos in Studio afterwards.

## 9. Audit
Submit the form using `AUDIT_FORM_DRAFT.md`: https://support.google.com/youtube/contact/yt_api_form
When approved: set `AUDIT_APPROVED` to `true`. From then on, every new episode is scheduled automatically.

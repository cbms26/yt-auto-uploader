"""CBMS works YouTube auto-uploader.

Runs on GitHub Actions every 30 minutes:
  1. Finds new episode folders in the Google Drive upload folder.
  2. Uploads the full video + Short with all details, schedules both.
  3. Sets the thumbnail and adds the full video to the series playlist.
  4. On later runs, posts the comments once each video is public.
  5. Opens a GitHub issue listing the 3 Studio-only steps (pin, end screen, related video).

State lives in state/state.json (committed back by the workflow) so nothing uploads twice.
"""

from __future__ import annotations

import datetime as dt
import io
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
STATE_PATH = ROOT / "state" / "state.json"
TZ = ZoneInfo(os.environ.get("CHANNEL_TZ", "Australia/Brisbane"))

# Best-time defaults (tuned for a US-heavy audience, posting from Brisbane):
# 10:00 Brisbane = 19:00 US Eastern the previous day.
DEFAULT_FULL_TIME = os.environ.get("DEFAULT_FULL_TIME", "10:00")
DEFAULT_SHORT_DELAY_MIN = int(os.environ.get("DEFAULT_SHORT_DELAY_MIN", "150"))
MIN_LEAD_HOURS = 3  # leave time for YouTube processing before going public
EPISODE_GAP_DAYS = int(os.environ.get("EPISODE_GAP_DAYS", "4"))  # days between episodes

YT_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.force-ssl",
]
DRIVE_SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]

DEFAULT_CREDIT = "🎙️ Voiceover, music & sound effects: ElevenLabs (elevenlabs.io)"
CATEGORY_FILM_ANIMATION = "1"


# ---------------------------------------------------------------- pure helpers
# (no Google calls, so they can be tested offline)

def load_state(path: Path | None = None) -> dict:
    path = path or STATE_PATH
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"episodes": {}}


def save_state(state: dict, path: Path | None = None) -> None:
    path = path or STATE_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def next_publish_slot(now_utc: dt.datetime, hhmm: str = DEFAULT_FULL_TIME,
                      taken: list[dt.datetime] | None = None,
                      gap_days: int | None = None) -> dt.datetime:
    """Next HH:MM local time that is at least MIN_LEAD_HOURS away and at least
    EPISODE_GAP_DAYS after the latest already-scheduled episode, so episodes never
    compete with each other in the Shorts feed."""
    gap = EPISODE_GAP_DAYS if gap_days is None else gap_days
    hour, minute = map(int, hhmm.split(":"))
    local_now = now_utc.astimezone(TZ)
    candidate = local_now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if taken:
        latest = max(t.astimezone(TZ) for t in taken).date()
        earliest = latest + dt.timedelta(days=gap)
        if candidate.date() < earliest:
            candidate = candidate.replace(year=earliest.year, month=earliest.month, day=earliest.day)
    while (candidate - local_now) < dt.timedelta(hours=MIN_LEAD_HOURS):
        candidate += dt.timedelta(days=1)
    return candidate.astimezone(dt.timezone.utc)


def resolve_full_time(schedule: dict, now_utc: dt.datetime, taken: list[dt.datetime]) -> dt.datetime:
    """upload.json schedule.full_local: 'auto' or 'YYYY-MM-DDTHH:MM' in channel time zone."""
    value = (schedule or {}).get("full_local", "auto")
    if value in (None, "", "auto"):
        return next_publish_slot(now_utc, taken=taken)
    local = dt.datetime.fromisoformat(value).replace(tzinfo=TZ)
    utc = local.astimezone(dt.timezone.utc)
    if utc - now_utc < dt.timedelta(hours=MIN_LEAD_HOURS):
        raise ValueError(f"schedule.full_local {value} is less than {MIN_LEAD_HOURS}h away")
    return utc


def with_credit(description: str, credit: str | None) -> str:
    if not credit or credit.strip() in description:
        return description.rstrip()
    return description.rstrip() + "\n\n" + credit.strip()


def short_description(desc: str, full_title: str, full_id: str) -> str:
    link_line = f"▶️ Full episode: {full_title} https://youtu.be/{full_id}"
    return link_line + "\n\n" + desc.strip()


def validate_spec(spec: dict) -> list[str]:
    errors = []
    if spec.get("ready") is not True:
        errors.append("ready is not true (episode not locked yet)")
    for part in ("full", "short"):
        p = spec.get(part)
        if not isinstance(p, dict):
            errors.append(f"missing '{part}' section")
            continue
        for key in ("file", "title", "description"):
            if not p.get(key):
                errors.append(f"{part}.{key} is empty")
        if len(p.get("title", "")) > 100:
            errors.append(f"{part}.title is over 100 characters")
        if "<" in p.get("title", "") + p.get("description", "") or ">" in p.get("title", "") + p.get("description", ""):
            errors.append(f"{part} title/description contains < or > (YouTube rejects these)")
        if len(p.get("description", "").encode("utf-8")) > 4800:
            errors.append(f"{part}.description is too long (keep under 4800 bytes incl. credit line)")
    if "made_for_kids" not in spec:
        errors.append("made_for_kids must be set explicitly (true/false)")
    if spec.get("full", {}).get("thumbnail") is None:
        errors.append("full.thumbnail is missing")
    tags = spec.get("full", {}).get("tags", [])
    if sum(len(t) + 2 for t in tags) > 480:
        errors.append("full.tags are over YouTube's 500-character limit")
    return errors


# ---------------------------------------------------------------- Google calls

def google_services():
    """Two logins: YouTube as the CBMS works brand account, Drive as the personal account
    (brand accounts have no Google Drive)."""
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    def creds(token_env: str, scopes: list[str]):
        return Credentials(
            token=None,
            refresh_token=os.environ[token_env],
            client_id=os.environ["GOOGLE_CLIENT_ID"],
            client_secret=os.environ["GOOGLE_CLIENT_SECRET"],
            token_uri="https://oauth2.googleapis.com/token",
            scopes=scopes,
        )

    yt = build("youtube", "v3", credentials=creds("YOUTUBE_REFRESH_TOKEN", YT_SCOPES), cache_discovery=False)
    drive = build("drive", "v3", credentials=creds("DRIVE_REFRESH_TOKEN", DRIVE_SCOPES), cache_discovery=False)
    return yt, drive


def drive_children(drive, folder_id: str, folders_only: bool = False) -> list[dict]:
    q = f"'{folder_id}' in parents and trashed = false"
    if folders_only:
        q += " and mimeType = 'application/vnd.google-apps.folder'"
    items, token = [], None
    while True:
        resp = drive.files().list(
            q=q, fields="nextPageToken, files(id, name, mimeType, size, md5Checksum, modifiedTime)",
            pageToken=token, supportsAllDrives=True, includeItemsFromAllDrives=True,
        ).execute()
        items += resp.get("files", [])
        token = resp.get("nextPageToken")
        if not token:
            return items


def drive_download(drive, file_id: str, dest: Path) -> Path:
    from googleapiclient.http import MediaIoBaseDownload

    req = drive.files().get_media(fileId=file_id, supportsAllDrives=True)
    with io.FileIO(dest, "wb") as fh:
        downloader = MediaIoBaseDownload(fh, req, chunksize=32 * 1024 * 1024)
        done = False
        while not done:
            _, done = downloader.next_chunk(num_retries=5)
    return dest


def yt_upload(yt, path: Path, body: dict) -> str:
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload

    media = MediaFileUpload(str(path), chunksize=16 * 1024 * 1024, resumable=True, mimetype="video/*")
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media, notifySubscribers=True)
    response, retries = None, 0
    while response is None:
        try:
            status, response = req.next_chunk()
            if status:
                print(f"    upload {int(status.progress() * 100)}%")
        except HttpError as e:
            if e.resp.status in (500, 502, 503, 504) and retries < 6:
                retries += 1
                time.sleep(2 ** retries)
                continue
            raise
    return response["id"]


def video_body(part: dict, spec: dict, publish_at: dt.datetime | None, description: str) -> dict:
    status = {
        "privacyStatus": "private",
        "selfDeclaredMadeForKids": bool(spec["made_for_kids"]),
        "containsSyntheticMedia": bool(spec.get("contains_synthetic_media", False)),
        "embeddable": True,
        "publicStatsViewable": True,
    }
    if publish_at is not None:
        status["publishAt"] = publish_at.strftime("%Y-%m-%dT%H:%M:%S.000Z")
    lang = spec.get("language", "en")
    return {
        "snippet": {
            "title": part["title"],
            "description": description,
            "tags": part.get("tags", []),
            "categoryId": part.get("category_id", spec.get("category_id", CATEGORY_FILM_ANIMATION)),
            "defaultLanguage": lang,
            "defaultAudioLanguage": lang,
        },
        "status": status,
    }


def ensure_playlist(yt, title: str, description: str = "") -> str:
    token = None
    while True:
        resp = yt.playlists().list(part="snippet", mine=True, maxResults=50, pageToken=token).execute()
        for pl in resp.get("items", []):
            if pl["snippet"]["title"].strip().lower() == title.strip().lower():
                return pl["id"]
        token = resp.get("nextPageToken")
        if not token:
            break
    created = yt.playlists().insert(part="snippet,status", body={
        "snippet": {"title": title, "description": description},
        "status": {"privacyStatus": "public"},
    }).execute()
    return created["id"]


def video_privacy(yt, video_id: str) -> str | None:
    items = yt.videos().list(part="status", id=video_id).execute().get("items", [])
    return items[0]["status"]["privacyStatus"] if items else None


def post_comment(yt, video_id: str, text: str) -> str:
    resp = yt.commentThreads().insert(part="snippet", body={
        "snippet": {"videoId": video_id, "topLevelComment": {"snippet": {"textOriginal": text}}}
    }).execute()
    return resp["id"]


def open_manual_steps_issue(slug: str, ep: dict) -> None:
    """Uses the workflow's GITHUB_TOKEN to open an issue (GitHub emails you)."""
    repo, token = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_TOKEN")
    if not repo or not token:
        print("    (no GITHUB_TOKEN; skipping manual-steps issue)")
        return
    import urllib.request

    full, short = ep["full"]["id"], ep["short"]["id"]
    body = (
        f"Episode **{slug}** is uploaded and scheduled.\n\n"
        f"- Full video goes public: {ep['full']['publish_at']} UTC\n"
        f"- Short goes public: {ep['short']['publish_at']} UTC\n\n"
        "YouTube's API can't do these, so do them in Studio (about 2 min):\n\n"
        f"- [ ] End screen 3:56-end, Best for viewer + Subscribe, both on the right: "
        f"https://studio.youtube.com/video/{full}/editor/endscreen\n"
        f"- [ ] After the full video is public: set it as the Short's Related video: "
        f"https://studio.youtube.com/video/{short}/edit\n"
        f"- [ ] After each goes public: pin the comment the bot posted (Comments tab)\n"
    )
    data = json.dumps({"title": f"Manual steps: {slug}", "body": body}).encode()
    req = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/issues", data=data, method="POST",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
    )
    with urllib.request.urlopen(req) as r:
        print(f"    opened issue {json.loads(r.read())['html_url']}")


# ---------------------------------------------------------------- main flow

def process_new_episode(yt, drive, folder: dict, state: dict, now_utc: dt.datetime, audit_ok: bool) -> None:
    slug = folder["name"]
    files = {f["name"]: f for f in drive_children(drive, folder["id"])}
    if "upload.json" not in files:
        print(f"  {slug}: no upload.json yet, skipping")
        return

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        spec = json.loads(drive_download(drive, files["upload.json"]["id"], tmp / "upload.json").read_text("utf-8"))
        errors = validate_spec(spec)
        for part in ("full", "short"):
            name = spec.get(part, {}).get("file")
            if name and (name not in files or not files[name].get("md5Checksum")):
                errors.append(f"{part}.file '{name}' not in folder (or still syncing)")
        thumb = spec.get("full", {}).get("thumbnail")
        if thumb and thumb not in files:
            errors.append(f"thumbnail '{thumb}' not in folder")
        if errors:
            print(f"  {slug}: not ready -> " + "; ".join(errors))
            state["episodes"].setdefault(slug, {})["last_error"] = errors
            return

        credit = spec.get("credit_line", DEFAULT_CREDIT)
        taken = [dt.datetime.fromisoformat(e["full"]["publish_at"]) for e in state["episodes"].values()
                 if e.get("full", {}).get("publish_at")]
        if audit_ok:
            full_at = resolve_full_time(spec.get("schedule", {}), now_utc, taken)
            delay = int(spec.get("schedule", {}).get("short_delay_minutes", DEFAULT_SHORT_DELAY_MIN))
            short_at = full_at + dt.timedelta(minutes=delay)
        else:
            full_at = short_at = None  # unaudited project: YouTube locks uploads private anyway
            print("  AUDIT_APPROVED is not true: uploading as private test, no schedule")

        ep = state["episodes"].setdefault(slug, {})
        ep.pop("last_error", None)

        # Full video
        print(f"  {slug}: uploading full video")
        full_path = drive_download(drive, files[spec["full"]["file"]]["id"], tmp / "full.mp4")
        full_desc = with_credit(spec["full"]["description"], credit)
        full_id = yt_upload(yt, full_path, video_body(spec["full"], spec, full_at, full_desc))
        ep["full"] = {"id": full_id, "publish_at": full_at.isoformat() if full_at else None,
                      "comment": spec["full"].get("pinned_comment"), "comment_id": None}
        save_state(state)  # save early so a crash never causes a double upload

        thumb_path = drive_download(drive, files[thumb]["id"], tmp / thumb)
        yt.thumbnails().set(videoId=full_id, media_body=str(thumb_path)).execute()

        playlist = spec.get("playlist")
        if playlist:
            pl_id = ensure_playlist(yt, playlist, spec.get("playlist_description", ""))
            yt.playlistItems().insert(part="snippet", body={
                "snippet": {"playlistId": pl_id, "resourceId": {"kind": "youtube#video", "videoId": full_id}}
            }).execute()

        # Short
        print(f"  {slug}: uploading Short")
        short_path = drive_download(drive, files[spec["short"]["file"]]["id"], tmp / "short.mp4")
        sdesc = with_credit(short_description(spec["short"]["description"], spec["full"]["title"], full_id), credit)
        short_id = yt_upload(yt, short_path, video_body(spec["short"], spec, short_at, sdesc))
        ep["short"] = {"id": short_id, "publish_at": short_at.isoformat() if short_at else None,
                       "comment": spec["short"].get("pinned_comment"), "comment_id": None}
        ep["uploaded_at"] = now_utc.isoformat()
        ep["audit_mode"] = audit_ok
        save_state(state)
        print(f"  {slug}: done -> full {full_id}, short {short_id}")
        if audit_ok:
            open_manual_steps_issue(slug, ep)


def post_pending_comments(yt, state: dict) -> None:
    for slug, ep in state["episodes"].items():
        for part in ("full", "short"):
            v = ep.get(part)
            if not v or not v.get("comment") or v.get("comment_id"):
                continue
            if video_privacy(yt, v["id"]) == "public":
                v["comment_id"] = post_comment(yt, v["id"], v["comment"])
                print(f"  {slug}: posted {part} comment (pin it in Studio)")


def main() -> int:
    needed = ["GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN", "DRIVE_REFRESH_TOKEN", "DRIVE_FOLDER_ID"]
    missing = [k for k in needed if not os.environ.get(k)]
    if missing:
        print("Setup not finished, skipping. Missing secrets: " + ", ".join(missing) + " (see SETUP.md)")
        return 0
    folder_id = os.environ["DRIVE_FOLDER_ID"]
    audit_ok = os.environ.get("AUDIT_APPROVED", "false").lower() == "true"
    now_utc = dt.datetime.now(dt.timezone.utc)
    state = load_state()
    yt, drive = google_services()
    me = yt.channels().list(part="snippet", mine=True).execute().get("items", [])
    print("Connected to YouTube channel: " + (me[0]["snippet"]["title"] if me else "NONE"))
    expected = os.environ.get("EXPECTED_CHANNEL", "CBMS works")
    if not me or me[0]["snippet"]["title"].strip().lower() != expected.lower():
        print(f"Wrong channel (expected '{expected}'). Re-run get_token.py and pick the right account.")
        return 1

    post_pending_comments(yt, state)
    save_state(state)

    for folder in sorted(drive_children(drive, folder_id, folders_only=True), key=lambda f: f["name"]):
        done = state["episodes"].get(folder["name"], {})
        if done.get("short", {}).get("id"):
            continue
        if done.get("full", {}).get("id"):
            print(f"  {folder['name']}: full uploaded but Short missing -> needs a manual look, skipping")
            continue
        process_new_episode(yt, drive, folder, state, now_utc, audit_ok)
        save_state(state)
    return 0


if __name__ == "__main__":
    sys.exit(main())

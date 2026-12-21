"""Run on your own PC to get the refresh tokens for GitHub Secrets.

You sign in TWICE because a YouTube brand account (CBMS works) has no Google Drive:

  pip install google-auth-oauthlib
  python uploader/get_token.py youtube path\\to\\client_secret.json
      -> pick the CBMS works brand account (shown as "WC26 Predicted")
  python uploader/get_token.py drive path\\to\\client_secret.json
      -> pick your personal account (the one that owns the Drive folder)

Paste the printed values into GitHub > repo > Settings > Secrets and variables > Actions.
Never commit these values or the client_secret.json file.
"""
import json
import sys

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPE_SETS = {
    "youtube": ([
        "https://www.googleapis.com/auth/youtube.upload",
        "https://www.googleapis.com/auth/youtube.force-ssl",
    ], "YOUTUBE_REFRESH_TOKEN"),
    "drive": (["https://www.googleapis.com/auth/drive.readonly"], "DRIVE_REFRESH_TOKEN"),
}

if len(sys.argv) != 3 or sys.argv[1] not in SCOPE_SETS:
    sys.exit("usage: python uploader/get_token.py youtube|drive client_secret.json")

scopes, secret_name = SCOPE_SETS[sys.argv[1]]
flow = InstalledAppFlow.from_client_secrets_file(sys.argv[2], scopes)
creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")
info = json.load(open(sys.argv[2]))["installed"]
print("\nAdd these as GitHub Actions secrets:\n")
if sys.argv[1] == "youtube":
    print("GOOGLE_CLIENT_ID     =", info["client_id"])
    print("GOOGLE_CLIENT_SECRET =", info["client_secret"])
print(f"{secret_name} =", creds.refresh_token)

"""Run ONCE on your own PC to get the refresh token for GitHub Secrets.

  pip install google-auth-oauthlib
  python uploader/get_token.py path\\to\\client_secret.json

A browser opens: sign in with the Google account that owns CBMS works,
pick the CBMS works channel if asked, and allow access.
The script prints GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET and GOOGLE_REFRESH_TOKEN.
Paste them into GitHub > repo > Settings > Secrets and variables > Actions.
Never commit these values or the client_secret.json file.
"""
import json
import sys

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.force-ssl",
    "https://www.googleapis.com/auth/drive.readonly",
]

if len(sys.argv) != 2:
    sys.exit("usage: python uploader/get_token.py client_secret.json")

flow = InstalledAppFlow.from_client_secrets_file(sys.argv[1], SCOPES)
creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")
info = json.load(open(sys.argv[1]))["installed"]
print("\nAdd these as GitHub Actions secrets:\n")
print("GOOGLE_CLIENT_ID     =", info["client_id"])
print("GOOGLE_CLIENT_SECRET =", info["client_secret"])
print("GOOGLE_REFRESH_TOKEN =", creds.refresh_token)

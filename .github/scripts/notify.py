import json, os, re, subprocess
import requests
import google.auth.transport.requests
from google.oauth2 import service_account

ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
LINK = re.compile(r"(?:youtu\.be/|[?&]v=|/embed/|/shorts/|/live/|/v/)([A-Za-z0-9_-]{11})")


def extract(value):
    value = (value or "").strip()
    if ID.match(value):
        return value
    m = LINK.search(value)
    return m.group(1) if m else ""


def videos(text):
    try:
        data = json.loads(text)
    except Exception:
        return {}
    out = {}
    for category in data.get("categories", {}).values():
        for v in category.get("videos", []):
            vid = extract(v.get("videoId"))
            if vid:
                out[vid] = v
    return out


def git_show(ref):
    r = subprocess.run(["git", "show", ref], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


new_text = open("video_play_list", encoding="utf-8").read()
old_text = git_show("HEAD~1:video_play_list")
if old_text is None:
    print("আগের সংস্করণ নেই, নোটিফিকেশন পাঠানো হলো না")
    raise SystemExit

old = videos(old_text)
added = [v for vid, v in videos(new_text).items() if vid not in old]
if not added:
    print("নতুন কোনো ভিডিও নেই")
    raise SystemExit

if len(added) == 1:
    v = added[0]
    title = "নতুন ভিডিও যুক্ত হয়েছে"
    body = v.get("title", "")
    if v.get("subtitle"):
        body += " • " + v["subtitle"]
else:
    title = "নতুন ভিডিও যুক্ত হয়েছে"
    body = f"{len(added)}টি নতুন ভিডিও দেখুন"

info = json.loads(os.environ["FIREBASE_SERVICE_ACCOUNT"])
creds = service_account.Credentials.from_service_account_info(
    info, scopes=["https://www.googleapis.com/auth/firebase.messaging"])
creds.refresh(google.auth.transport.requests.Request())

resp = requests.post(
    f"https://fcm.googleapis.com/v1/projects/{info['project_id']}/messages:send",
    headers={"Authorization": f"Bearer {creds.token}"},
    json={"message": {
        "topic": "new_videos",
        "data": {"title": title, "body": body},
        "android": {"priority": "HIGH"},
    }},
    timeout=30,
)
print(resp.status_code, resp.text)
resp.raise_for_status()

import os
import json
import urllib.request
import urllib.error
from dotenv import load_dotenv

# .env se token aur person ID padho
load_dotenv()
TOKEN = os.getenv("LINKEDIN_ACCESS_TOKEN")
AUTHOR = os.getenv("LINKEDIN_PERSON_URN")

if not TOKEN or not AUTHOR:
    print("Token ya Person URN .env mein nahi mila. Pehle get_token.py chalao.")
    raise SystemExit

# Ye sirf test post hai
TEXT = "Test post: ye mera pehla automated post hai, Python aur LinkedIn API se bheja gaya."

print("Ye post jayegi (sirf connections ko dikhegi):\n")
print(TEXT)
if input("\nPost karu? (yes/no): ").strip().lower() != "yes":
    print("Post nahi hui. Band kar raha hoon.")
    raise SystemExit

body = {
    "author": AUTHOR,
    "lifecycleState": "PUBLISHED",
    "specificContent": {
        "com.linkedin.ugc.ShareContent": {
            "shareCommentary": {"text": TEXT},
            "shareMediaCategory": "NONE",
        }
    },
    "visibility": {"com.linkedin.ugc.MemberNetworkVisibility": "CONNECTIONS"},
}

req = urllib.request.Request(
    "https://api.linkedin.com/v2/ugcPosts",
    data=json.dumps(body).encode("utf-8"),
    headers={
        "Authorization": f"Bearer {TOKEN}",
        "Content-Type": "application/json",
        "X-Restli-Protocol-Version": "2.0.0",
    },
)

try:
    with urllib.request.urlopen(req) as r:
        print("Post ho gayi! Status:", r.status)
        print("Post ID:", r.headers.get("x-restli-id"))
except urllib.error.HTTPError as e:
    print("Error:", e.code)
    print(e.read().decode())
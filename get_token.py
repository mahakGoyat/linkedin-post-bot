import os
import secrets
import json
import webbrowser
import urllib.parse
import urllib.request
import urllib.error
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from dotenv import load_dotenv

# .env se Client ID aur Secret padho
load_dotenv()
CLIENT_ID = os.getenv("LINKEDIN_CLIENT_ID")
CLIENT_SECRET = os.getenv("LINKEDIN_CLIENT_SECRET")

# Ye wahi URL hai jo LinkedIn app ki Auth tab mein add kiya tha
REDIRECT_URI = "http://localhost:8080/callback"
# openid+profile = naam/ID ke liye, w_member_social = post karne ke liye
SCOPES = "openid profile w_member_social"
ENV_PATH = ".env"

if not CLIENT_ID or not CLIENT_SECRET:
    print("LINKEDIN_CLIENT_ID ya LINKEDIN_CLIENT_SECRET .env mein nahi mila.")
    raise SystemExit

# State = security check, taaki koi aur request na ghus jaye
STATE = secrets.token_urlsafe(16)
result = {}


class CallbackHandler(BaseHTTPRequestHandler):
    # LinkedIn Allow ke baad browser ko yahan bhejta hai
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path != "/callback":
            self.send_response(404)
            self.end_headers()
            return
        params = urllib.parse.parse_qs(parsed.query)
        result["code"] = params.get("code", [None])[0]
        result["state"] = params.get("state", [None])[0]
        result["error"] = params.get("error", [None])[0]
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write("<h2>Ho gaya! Ye tab band kar sakte ho.</h2>".encode("utf-8"))

    def log_message(self, *args):
        pass  # terminal mein extra log nahi


def save_env(key, value):
    # .env mein key update karo, na ho to add karo. Baaki lines same rehti hain.
    lines = []
    if os.path.exists(ENV_PATH):
        with open(ENV_PATH, "r", encoding="utf-8") as f:
            lines = f.read().splitlines()
    new_line = f"{key}={value}"
    for i, line in enumerate(lines):
        if line.startswith(key + "="):
            lines[i] = new_line
            break
    else:
        lines.append(new_line)
    with open(ENV_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


# 1) Allow wala page browser mein kholo
auth_url = "https://www.linkedin.com/oauth/v2/authorization?" + urllib.parse.urlencode({
    "response_type": "code",
    "client_id": CLIENT_ID,
    "redirect_uri": REDIRECT_URI,
    "state": STATE,
    "scope": SCOPES,
})
print("Browser khul raha hai. LinkedIn par Allow dabao...")
webbrowser.open(auth_url)

# 2) Chhota local server chalao jo code pakde
server = HTTPServer(("localhost", 8080), CallbackHandler)
server.timeout = 300
while "code" not in result and "error" not in result:
    server.handle_request()
server.server_close()

if result.get("error") or not result.get("code"):
    print("Allow nahi hua ya error aaya:", result.get("error"))
    raise SystemExit
if result.get("state") != STATE:
    print("State match nahi hua. Dobara try karo.")
    raise SystemExit

# 3) Code dekar access token lo
data = urllib.parse.urlencode({
    "grant_type": "authorization_code",
    "code": result["code"],
    "redirect_uri": REDIRECT_URI,
    "client_id": CLIENT_ID,
    "client_secret": CLIENT_SECRET,
}).encode()
try:
    req = urllib.request.Request(
        "https://www.linkedin.com/oauth/v2/accessToken", data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req) as r:
        token_data = json.load(r)
except urllib.error.HTTPError as e:
    print("Token lene mein error:", e.code, e.read().decode())
    raise SystemExit

access_token = token_data["access_token"]
expiry = date.today() + timedelta(seconds=token_data["expires_in"])

# 4) Tumhari person ID lo (post ke liye chahiye)
req = urllib.request.Request(
    "https://api.linkedin.com/v2/userinfo",
    headers={"Authorization": f"Bearer {access_token}"})
with urllib.request.urlopen(req) as r:
    sub = json.load(r)["sub"]

# 5) .env mein save karo (token print nahi karte)
save_env("LINKEDIN_ACCESS_TOKEN", access_token)
save_env("LINKEDIN_TOKEN_EXPIRES_AT", expiry.isoformat())
save_env("LINKEDIN_PERSON_URN", f"urn:li:person:{sub}")

print(f"Token save ho gaya. Expiry: {expiry.isoformat()}")
print("Person URN save ho gaya.")
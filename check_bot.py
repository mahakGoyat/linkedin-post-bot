import os
import json
import urllib.request
import urllib.error
from dotenv import load_dotenv

# .env se token padho
load_dotenv()
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
BASE = f"https://api.telegram.org/bot{TOKEN}"


def call(method):
    with urllib.request.urlopen(BASE + method) as r:
        return json.load(r)["result"]


try:
    me = call("/getMe")
    print("Ye token is bot ka hai: @" + me["username"])
    info = call("/getWebhookInfo")
    print("Webhook:", info.get("url") or "(koi nahi)")
    print("Bot ke paas pending messages:", len(call("/getUpdates")))
except urllib.error.HTTPError as e:
    print("Telegram ne token reject kiya. Error:", e.code)
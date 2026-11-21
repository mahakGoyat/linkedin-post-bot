import os
import json
import urllib.request
from dotenv import load_dotenv

# .env se bot token padho
load_dotenv()
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
ENV_PATH = ".env"

if not TOKEN:
    print("TELEGRAM_BOT_TOKEN .env mein nahi mila.")
    raise SystemExit

BASE = f"https://api.telegram.org/bot{TOKEN}"


def save_env(key, value):
    # .env mein key update karo ya nayi add karo, baaki lines same rehti hain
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


# 1) Bot ke paas aaye messages padho
with urllib.request.urlopen(BASE + "/getUpdates") as r:
    updates = json.load(r)["result"]

chat_ids = [u["message"]["chat"]["id"] for u in updates if "message" in u]
if not chat_ids:
    print("Koi message nahi mila. Telegram par bot ko 'hello' bhejo, phir dobara chalao.")
    raise SystemExit

# Sabse naya message jis chat se aaya, wahi tumhari chat hai
chat_id = chat_ids[-1]
save_env("TELEGRAM_CHAT_ID", chat_id)
print("Chat ID save ho gaya.")

# 2) Test message bhejo
data = json.dumps({
    "chat_id": chat_id,
    "text": "Namaste Mahak! Bot connect ho gaya.",
}).encode("utf-8")
req = urllib.request.Request(
    BASE + "/sendMessage", data=data,
    headers={"Content-Type": "application/json"})
urllib.request.urlopen(req)
print("Test message bhej diya. Telegram check karo.")
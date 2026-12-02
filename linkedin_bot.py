import os
import sys
import json
import shutil
import http.client
import time
import urllib.request
import urllib.error
from datetime import date, datetime

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:      # GitHub par keys Secrets se aati hain, .env ki zaroorat nahi
    pass

# GitHub Secrets mein kabhi extra space ya nayi line aa jaati hai (copy karte waqt).
# Isse "Connection error" jaisi galti aati hai, isliye sab keys se wo hata do.
for _name, _value in list(os.environ.items()):
    os.environ[_name] = _value.strip()

TG_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID = int(os.getenv("TELEGRAM_CHAT_ID", "0"))
LI_TOKEN = os.getenv("LINKEDIN_ACCESS_TOKEN")
AUTHOR = os.getenv("LINKEDIN_PERSON_URN")
EXPIRES = os.getenv("LINKEDIN_TOKEN_EXPIRES_AT")

# Pehle test ke liye "CONNECTIONS". Asli use ke liye "PUBLIC" kar dena.
VISIBILITY = "PUBLIC"
WAIT_SECONDS = int(os.getenv("WAIT_SECONDS", "600"))  # sirf local mode ka intezaar (seconds)
MAX_ROUNDS = 5  # local mode mein Regenerate ki hadd

# GitHub wale mode mein pending draft yahan rakha jaata hai
STATE_DIR = "pending"
STATE_FILE = os.path.join(STATE_DIR, "state.json")
POSTER_FILE = os.path.join(STATE_DIR, "poster.png")

TG = f"https://api.telegram.org/bot{TG_TOKEN}"


def tg(method, payload=None):
    # Telegram ko request bhejne ka helper. Network tute to 4 baar dobara koshish karta hai
    data = json.dumps(payload or {}).encode("utf-8")
    for attempt in range(4):
        try:
            req = urllib.request.Request(
                TG + "/" + method, data=data,
                headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)["result"]
        except urllib.error.HTTPError:
            raise  # galat token jaisi asli galti par dobara koshish nahi
        except (OSError, http.client.HTTPException):
            if attempt == 3:
                raise
            print("Network tut gaya, dobara koshish kar raha hoon...")


def send_text(text):
    tg("sendMessage", {"chat_id": CHAT_ID, "text": text})


def send_photo(path, caption=""):
    # Poster ki photo Telegram par bhejta hai (file upload). Network tute to dobara koshish karta hai
    boundary = "----mahakboundary7d4a"
    with open(path, "rb") as f:
        img = f.read()
    parts = []
    for name, value in (("chat_id", str(CHAT_ID)), ("caption", caption)):
        parts.append(
            ("--%s\r\nContent-Disposition: form-data; name=\"%s\"\r\n\r\n%s\r\n"
             % (boundary, name, value)).encode("utf-8"))
    parts.append(
        ("--%s\r\nContent-Disposition: form-data; name=\"photo\"; filename=\"poster.png\"\r\n"
         "Content-Type: image/png\r\n\r\n" % boundary).encode("utf-8"))
    parts.append(img)
    parts.append(("\r\n--%s--\r\n" % boundary).encode("utf-8"))
    data = b"".join(parts)
    for attempt in range(4):
        try:
            req = urllib.request.Request(
                TG + "/sendPhoto", data=data,
                headers={"Content-Type": "multipart/form-data; boundary=" + boundary})
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.load(r)["result"]
        except urllib.error.HTTPError:
            raise
        except (OSError, http.client.HTTPException):
            if attempt == 3:
                raise
            print("Network tut gaya, photo dobara bhej raha hoon...")


def send_draft(text, draft_id=""):
    # Draft ke neeche 3 buttons. Button mein draft ki id bhi hoti hai, taaki purane draft ka button kaam na kare
    suffix = ":" + draft_id if draft_id else ""
    tg("sendMessage", {
        "chat_id": CHAT_ID,
        "text": "Naya LinkedIn draft:\n\n" + text,
        "reply_markup": {"inline_keyboard": [
            [{"text": "Approve", "callback_data": "approve" + suffix},
             {"text": "Regenerate", "callback_data": "regen" + suffix}],
            [{"text": "Reject", "callback_data": "reject" + suffix}],
        ]},
    })


def wait_for_choice():
    # Purane updates saaf karo, phir button dabne ka intezaar karo
    old = tg("getUpdates", {"offset": -1})
    offset = old[-1]["update_id"] + 1 if old else 0
    waited = 0
    while waited < WAIT_SECONDS:
        updates = tg("getUpdates", {
            "offset": offset, "timeout": 30,
            "allowed_updates": ["callback_query"]})
        waited += 30
        for u in updates:
            offset = u["update_id"] + 1
            cq = u.get("callback_query")
            # Sirf tumhari chat ka button maana jayega
            if cq and cq["message"]["chat"]["id"] == CHAT_ID:
                tg("answerCallbackQuery", {"callback_query_id": cq["id"]})
                return cq["data"].split(":")[0]
    return None


def upload_image_to_linkedin(path):
    # LinkedIn par image upload karta hai aur uska asset ID return karta hai
    reg_body = {"registerUploadRequest": {
        "recipes": ["urn:li:digitalmediaRecipe:feedshare-image"],
        "owner": AUTHOR,
        "serviceRelationships": [{
            "relationshipType": "OWNER",
            "identifier": "urn:li:userGeneratedContent"}]}}
    req = urllib.request.Request(
        "https://api.linkedin.com/v2/assets?action=registerUpload",
        data=json.dumps(reg_body).encode("utf-8"),
        headers={"Authorization": f"Bearer {LI_TOKEN}",
                 "Content-Type": "application/json",
                 "X-Restli-Protocol-Version": "2.0.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        value = json.load(r)["value"]
    upload_url = value["uploadMechanism"][
        "com.linkedin.digitalmedia.uploading.MediaUploadHttpRequest"]["uploadUrl"]
    asset = value["asset"]

    with open(path, "rb") as f:
        img = f.read()
    put = urllib.request.Request(
        upload_url, data=img, method="PUT",
        headers={"Authorization": f"Bearer {LI_TOKEN}",
                 "Content-Type": "application/octet-stream"})
    with urllib.request.urlopen(put, timeout=120) as r:
        r.read()
    return asset


def post_to_linkedin(text, image_path=None):
    content = {"shareCommentary": {"text": text}, "shareMediaCategory": "NONE"}
    try:
        if image_path:
            asset = upload_image_to_linkedin(image_path)
            content["shareMediaCategory"] = "IMAGE"
            content["media"] = [{"status": "READY", "media": asset}]
    except urllib.error.HTTPError as e:
        return False, f"Image upload fail: {e.code} {e.read().decode()}"
    except Exception as e:
        return False, f"Image upload fail: {e}"

    body = {
        "author": AUTHOR,
        "lifecycleState": "PUBLISHED",
        "specificContent": {"com.linkedin.ugc.ShareContent": content},
        "visibility": {"com.linkedin.ugc.MemberNetworkVisibility": VISIBILITY},
    }
    req = urllib.request.Request(
        "https://api.linkedin.com/v2/ugcPosts",
        data=json.dumps(body).encode("utf-8"),
        headers={"Authorization": f"Bearer {LI_TOKEN}",
                 "Content-Type": "application/json",
                 "X-Restli-Protocol-Version": "2.0.0"})
    try:
        with urllib.request.urlopen(req) as r:
            return True, r.headers.get("x-restli-id")
    except urllib.error.HTTPError as e:
        return False, f"{e.code} {e.read().decode()}"


def pick_topic():
    # topics.txt se aaj ka topic chunta hai (har din agla topic, list ghoomti rehti hai)
    with open("topics.txt", encoding="utf-8") as f:
        topics = [l.strip() for l in f if l.strip() and not l.startswith("#")]
    if not topics:
        raise SystemExit("topics.txt khali hai.")
    return topics[date.today().toordinal() % len(topics)]


def token_ok():
    # Token expiry check. False matlab token expire ho gaya.
    days_left = (date.fromisoformat(EXPIRES) - date.today()).days
    if days_left <= 0:
        send_text("LinkedIn token expire ho gaya. get_token.py chalao aur GitHub Secrets badlo.")
        print("Token expire ho gaya.")
        return False
    if days_left <= 10:
        send_text(f"Reminder: LinkedIn token {days_left} din mein expire hoga. get_token.py chalao.")
    return True


def make_poster_safe(topic, path):
    # Poster banata hai aur Telegram par bhejta hai. Na bane to None return karta hai.
    from make_poster import make_poster
    try:
        print("Poster ban raha hai...")
        make_poster(topic, path)
        send_photo(path, "Is poster ke saath post hogi")
        return path
    except Exception as e:
        print("Poster nahi bana:", e)
        send_text("Poster nahi ban paya, approve karne par sirf text post hogi.")
        if os.path.exists(path):
            os.remove(path)
        return None


# ---------- Local mode: python linkedin_bot.py ----------
def main():
    if not (TG_TOKEN and CHAT_ID and LI_TOKEN and AUTHOR and EXPIRES):
        print(".env mein koi key kam hai. Pehle get_token.py aur get_chat_id.py chalao.")
        return
    if not token_ok():
        return
    from generate_post import generate_post

    topic = input("Post ka topic likho: ").strip()
    for _ in range(MAX_ROUNDS):
        print("Draft ban raha hai...")
        draft = generate_post(topic)
        poster = make_poster_safe(topic, "poster.png")
        send_draft(draft)
        print("Draft Telegram par bhej diya. Approve/Reject dabao...")
        choice = wait_for_choice()

        if choice == "approve":
            ok, info = post_to_linkedin(draft, poster)
            if ok:
                send_text("Post ho gayi! ID: " + str(info))
                print("Post ho gayi.")
            else:
                send_text("Post fail hui: " + info)
                print("Post fail hui:", info)
            return
        elif choice == "regen":
            send_text("Naya draft aur naya poster bana raha hoon...")
            continue
        else:
            send_text("Reject ya time over. Post nahi hui.")
            print("Post nahi hui.")
            return
    send_text("Regenerate ki hadd poori ho gayi. Post nahi hui.")


# ---------- GitHub mode ----------
def new_draft_round(topic):
    # Naya draft + poster banao, Telegram par bhejo, aur pending state save karo
    from generate_post import generate_post
    os.makedirs(STATE_DIR, exist_ok=True)
    draft_id = datetime.now().strftime("%Y%m%d%H%M%S")
    print("Draft ban raha hai...")
    draft = generate_post(topic)
    poster = make_poster_safe(topic, POSTER_FILE)
    send_draft(draft, draft_id)
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump({"id": draft_id, "topic": topic, "draft": draft,
                   "has_poster": bool(poster)}, f, ensure_ascii=False)
    print("Draft bhej diya aur pending save kar diya. Jab chaho tab button dabao.")


def run_draft():
    # Roz ek baar chalta hai: aaj ka topic, naya draft + poster, Telegram par bhejo
    if not (TG_TOKEN and CHAT_ID and LI_TOKEN and AUTHOR and EXPIRES):
        print("Secrets mein koi key kam hai.")
        sys.exit(1)
    if not token_ok():
        sys.exit(1)
    topic = os.getenv("TOPIC", "").strip() or pick_topic()
    print("Aaj ka topic:", topic)
    if os.path.exists(STATE_FILE):
        send_text("Pichla draft abhi tak pending tha, use cancel kar diya.")
    send_text("Aaj ka topic: " + topic)
    new_draft_round(topic)


def run_wait(minutes):
    # Draft bhejne ke baad itne minute tak yahin ruk kar button ka intezaar karta hai.
    # Approve dabate hi post ho jati hai, Button Check ko alag se chalana nahi padta.
    diagnose()
    deadline = time.time() + minutes * 60
    print(f"Button ka intezaar kar raha hoon ({minutes} minute tak)...")
    while os.path.exists(STATE_FILE) and time.time() < deadline:
        run_poll(wait=25)
    if os.path.exists(STATE_FILE):
        send_text("Abhi tak koi button nahi dabaya. Baad mein Approve dabaogi to Button Check "
                  "workflow post kar dega (ya use Run workflow se chalao).")
        print("Intezaar ka time khatam, draft pending hai.")


def remove_buttons(cq):
    # Jis message ka button dabaya, uske buttons hata deta hai (dobara na dabe)
    try:
        tg("editMessageReplyMarkup", {
            "chat_id": CHAT_ID, "message_id": cq["message"]["message_id"],
            "reply_markup": {"inline_keyboard": []}})
    except Exception as e:
        print("Buttons nahi hate:", e)


def clear_pending():
    shutil.rmtree(STATE_DIR, ignore_errors=True)


def diagnose():
    # Log mein saaf dikhane ke liye: Telegram bot par koi webhook to nahi laga, kitne updates pending hain
    try:
        info = tg("getWebhookInfo")
        print("Telegram webhook url:", info.get("url") or "(koi nahi)",
              "| pending updates:", info.get("pending_update_count"),
              "| last error:", info.get("last_error_message") or "-")
        if info.get("url"):
            tg("deleteWebhook", {})
            print("Webhook mila tha, hata diya.")
    except Exception as e:
        print("Diagnose fail:", e)


def run_poll(wait=0):
    # Dekhta hai ki tumne koi button dabaya ya nahi.
    # wait > 0 ho to Telegram se itne second tak button ka intezaar karta hai (long polling)
    if not os.path.exists(STATE_FILE):
        print("Koi pending draft nahi.")
        return
    with open(STATE_FILE, encoding="utf-8") as f:
        state = json.load(f)

    if not wait:
        diagnose()
    updates = tg("getUpdates", {"allowed_updates": ["callback_query"], "timeout": wait})
    if not updates:
        if not wait:
            print("Abhi tak koi button nahi dabaya.")
        return
    # Pehle updates confirm kar do, taaki wahi button dobara na chale
    last_id = max(u["update_id"] for u in updates)
    tg("getUpdates", {"offset": last_id + 1, "allowed_updates": ["callback_query"]})

    handled = False
    for u in updates:
        cq = u.get("callback_query")
        if not cq or cq["message"]["chat"]["id"] != CHAT_ID:
            continue
        action, _, draft_id = cq["data"].partition(":")
        print("Button mila:", action, "| button ka draft id:", draft_id, "| abhi ka draft id:", state["id"])
        try:
            tg("answerCallbackQuery", {"callback_query_id": cq["id"]})
        except Exception:
            pass  # der se aaye button ka jawab dena kabhi fail hota hai, koi baat nahi
        if draft_id != state["id"]:
            send_text("Ye button purane draft ka tha, ab kaam nahi karega.")
            continue
        if handled:
            continue
        handled = True

        if action == "approve":
            poster = POSTER_FILE if state.get("has_poster") and os.path.exists(POSTER_FILE) else None
            ok, info = post_to_linkedin(state["draft"], poster)
            if ok:
                remove_buttons(cq)
                send_text("Post ho gayi! ID: " + str(info))
                print("Post ho gayi.")
                clear_pending()
            else:
                send_text("Post fail hui: " + info + "\nButton dobara dabakar koshish kar sakti ho.")
                print("Post fail hui:", info)
        elif action == "regen":
            remove_buttons(cq)
            send_text("Naya draft aur naya poster bana raha hoon...")
            new_draft_round(state["topic"])
        else:
            remove_buttons(cq)
            send_text("Reject kiya. Post nahi hui.")
            print("Reject hua.")
            clear_pending()


if __name__ == "__main__":
    if "--draft" in sys.argv:
        run_draft()
    elif "--wait" in sys.argv:
        run_wait(int(os.getenv("WAIT_MINUTES", "30")))
    elif "--poll" in sys.argv:
        run_poll()
    else:
        main()

import os
import io
import json
import random
import re
import urllib.error
import urllib.parse
import urllib.request
from dotenv import load_dotenv
from groq import Groq
from PIL import Image, ImageDraw, ImageFont, ImageFilter

load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
PIXABAY_API_KEY = os.getenv("PIXABAY_API_KEY")

W, H = 1080, 1350          # LinkedIn ke liye vertical poster

# Alag-alag font (jo tumhare computer par mile wahi use honge)
FONT_FILES = [
    "C:/Windows/Fonts/segoeuib.ttf",
    "C:/Windows/Fonts/georgiab.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/impact.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
]
AVAILABLE_FONTS = [p for p in FONT_FILES if os.path.exists(p)]

STYLES = ["left", "center", "bottom", "card"]
ACCENTS = [(255, 196, 0), (255, 99, 71), (64, 224, 208), (255, 255, 255), (144, 238, 144)]


def load_font(size, path=None):
    if path is None and AVAILABLE_FONTS:
        path = AVAILABLE_FONTS[0]
    if path:
        return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def get_headline_and_keyword(topic):
    # Groq se chhota headline aur photo-search ka English keyword mangta hai
    client = Groq(api_key=GROQ_API_KEY)
    prompt = (
        "For a LinkedIn poster about the topic below, return ONLY a JSON object "
        'with two keys: "headline" (a catchy headline of 4 to 8 words, simple '
        'English, no hashtags, no emoji) and "keyword" (2 to 3 English words '
        "for a background photo search. The keyword must describe objects or a "
        "place, NOT people: for example \"laptop desk\", \"books workspace\", "
        "\"notebook coffee\", \"city skyline\". Never use words like student, "
        "people, man, woman, boy, girl, team, face. The photo should feel "
        "calm, bright and positive.)\n"
        f"Topic: {topic}"
    )
    resp = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[{"role": "user", "content": prompt}],
    )
    text = resp.choices[0].message.content.strip()
    match = re.search(r"\{.*\}", text, re.S)
    data = json.loads(match.group(0))
    headline = str(data["headline"]).strip().strip('"')
    keyword = str(data["keyword"]).strip()
    return headline, keyword


def fetch_photo(keyword):
    # Pixabay se photo laata hai. Kuch na mile to None return karta hai.
    if not PIXABAY_API_KEY:
        return None
    headers = {"User-Agent": "Mozilla/5.0"}
    params = {
        "key": PIXABAY_API_KEY,
        "q": keyword,
        "image_type": "photo",
        "orientation": "vertical",
        "min_width": 1000,
        "min_height": 1200,
        "editors_choice": "true",
        "safesearch": "true",
        "per_page": 10,
    }
    try:
        for attempt in range(2):
            if attempt == 1:
                params.pop("editors_choice", None)   # dobara bina editor's choice ke
            url = "https://pixabay.com/api/?" + urllib.parse.urlencode(params)
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=30) as r:
                hits = json.load(r).get("hits", [])
            if hits:
                pick = random.choice(hits[:5])      # top 5 mein se koi ek
                img_url = pick.get("largeImageURL")
                req = urllib.request.Request(img_url, headers=headers)
                with urllib.request.urlopen(req, timeout=60) as r:
                    return Image.open(io.BytesIO(r.read())).convert("RGB")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "ignore")[:200]
        print("Pixabay error:", e.code, body)
    except Exception as e:
        print("Pixabay se photo nahi mili:", e)
    return None


def cover_crop(img, w, h):
    # Photo ko poster ke size mein bina kheenche fit karta hai
    scale = max(w / img.width, h / img.height)
    img = img.resize((int(img.width * scale) + 1, int(img.height * scale) + 1), Image.LANCZOS)
    left = (img.width - w) // 2
    top = (img.height - h) // 2
    return img.crop((left, top, left + w, top + h))


def gradient_background():
    # Photo na mile to ye simple gradient background banta hai
    top, bottom = (20, 40, 90), (110, 50, 150)
    img = Image.new("RGB", (W, H))
    px = img.load()
    for y in range(H):
        t = y / (H - 1)
        color = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        for x in range(W):
            px[x, y] = color
    return img


def wrap_text(draw, text, font, max_width):
    words = text.split()
    lines, line = [], ""
    for word in words:
        test = (line + " " + word).strip()
        if draw.textlength(test, font=font) <= max_width:
            line = test
        else:
            if line:
                lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def build_poster(headline, photo, out_path, style=None):
    style = style or random.choice(STYLES)
    accent = random.choice(ACCENTS)
    font_path = random.choice(AVAILABLE_FONTS) if AVAILABLE_FONTS else None
    print("Style:", style)

    base = cover_crop(photo, W, H) if photo else gradient_background()
    if photo:
        base = base.filter(ImageFilter.GaussianBlur(2))
    base = base.convert("RGBA")

    # Text padhne layak rahe isliye gehra overlay
    start, extra = (80, 110) if style != "bottom" else (40, 190)
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    for y in range(H):
        alpha = int(start + extra * (y / H))
        odraw.line([(0, y), (W, y)], fill=(5, 10, 25, min(alpha, 235)))
    base = Image.alpha_composite(base, overlay)

    draw = ImageDraw.Draw(base)
    margin = 90
    max_width = W - 2 * margin
    if style == "card":
        max_width = W - 2 * (margin + 40)
    text = headline.upper() if style == "bottom" else headline

    # Headline: bada font, jab tak 5 line ke andar na aaye tab tak chhota karte hain
    size = 120
    while size > 56:
        font = load_font(size, font_path)
        lines = wrap_text(draw, text, font, max_width)
        if len(lines) <= 5:
            break
        size -= 6
    line_h = int(size * 1.2)
    block_h = line_h * len(lines)
    widths = [draw.textlength(l, font=font) for l in lines]
    block_w = max(widths)

    center = style in ("center", "card")
    if style == "bottom":
        y0 = H - 170 - block_h - 40
    else:
        y0 = (H - block_h) // 2

    if style == "card":
        pad = 50
        card = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        cdraw = ImageDraw.Draw(card)
        x0 = (W - block_w) / 2 - pad
        cdraw.rounded_rectangle(
            [x0, y0 - pad, x0 + block_w + 2 * pad, y0 + block_h + pad + 30],
            radius=28, fill=(0, 0, 0, 150))
        base = Image.alpha_composite(base, card)
        draw = ImageDraw.Draw(base)

    y = y0
    for line, w in zip(lines, widths):
        x = (W - w) / 2 if center else margin
        draw.text((x + 3, y + 3), line, font=font, fill=(0, 0, 0, 160))
        draw.text((x, y), line, font=font, fill=(255, 255, 255, 255))
        y += line_h

    # Headline ke neeche chhoti accent line
    lx = (W - 140) / 2 if center else margin
    draw.rectangle([lx, y + 14, lx + 140, y + 22], fill=accent + (255,))

    base.convert("RGB").save(out_path, "PNG")
    return out_path


def make_poster(topic, out_path="poster.png"):
    headline, keyword = get_headline_and_keyword(topic)
    print("Headline:", headline)
    print("Photo keyword:", keyword)
    photo = fetch_photo(keyword)
    if photo is None:
        print("Photo nahi mili, gradient poster bana rahi hoon.")
    build_poster(headline, photo, out_path)
    return out_path


if __name__ == "__main__":
    if not GROQ_API_KEY:
        print("GROQ_API_KEY .env mein nahi mili.")
        raise SystemExit
    topic = input("Poster ka topic likho: ").strip()
    path = make_poster(topic)
    print("Poster ban gaya:", path)
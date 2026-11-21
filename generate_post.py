import os
from dotenv import load_dotenv
from groq import Groq

# .env se key aur model ka naam padho
load_dotenv()
API_KEY = os.getenv("GROQ_API_KEY")
MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

# AI ko batate hain ki post kaisi likhni hai
SYSTEM_PROMPT = """You write LinkedIn posts for Mahak Goyat, a final-year BA student
learning Digital Marketing with AI and building web projects.
Rules:
- 110 to 160 words, simple English, first person, friendly and honest.
- Start with a strong one-line hook. Short paragraphs, blank line between them.
- Never invent tools, courses, projects, numbers or personal experiences. Use only what the topic gives you; stay general if unsure.
- End with one simple question to invite comments.
- Put exactly 3 relevant hashtags alone on the final line, after a blank line.
- Use at most 1 emoji. Output only the post text, nothing else."""


def generate_post(topic):
    # Topic dekar Groq se draft mangta hai aur text return karta hai
    client = Groq(api_key=API_KEY)
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Topic: {topic}"},
        ],
    )
    return response.choices[0].message.content.strip()


if __name__ == "__main__":
    if not API_KEY:
        print("GROQ_API_KEY .env mein nahi mili.")
        raise SystemExit
    topic = input("Post ka topic likho: ").strip()
    print("\nDraft ban raha hai...\n")
    print(generate_post(topic))
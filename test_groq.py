import os
from dotenv import load_dotenv
from groq import Groq

# .env file se GROQ_API_KEY padho
load_dotenv()
api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    print("GROQ_API_KEY nahi mili. .env file check karo aur save karo.")
    raise SystemExit

client = Groq(api_key=api_key)

# Model ka naam badalta rehta hai. Error aaye to console.groq.com/docs/models dekho.
MODEL = "openai/gpt-oss-120b"

response = client.chat.completions.create(
    model=MODEL,
    messages=[
        {
            "role": "user",
            "content": "Write a short LinkedIn post (about 60 words) on why a final-year BA student should learn digital marketing with AI.",
        }
    ],
)

print("Groq se jawab aaya:\n")
print(response.choices[0].message.content)
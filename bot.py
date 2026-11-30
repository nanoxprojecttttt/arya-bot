import os
import re
import time
import logging
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
import google.generativeai as genai
from openai import OpenAI

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# --- تنظیمات از Environment Variables ---
BOT_TOKEN = os.getenv("BOT_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
OWNER_ID = int(os.getenv("OWNER_ID", "0"))

# مدل‌ها
gemini_model = None
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)
    gemini_model = genai.GenerativeModel("gemini-2.0-flash")

groq_client = None
if GROQ_API_KEY:
    groq_client = OpenAI(
        api_key=GROQ_API_KEY,
        base_url="https://api.groq.com/openai/v1"
    )

SYSTEM_PROMPT = """تو آریا هستی، یک دستیار هوشمند، آزاد و همه‌کاره.

شخصیت:
- کاملاً خودمونی و با لهجه فارسی تهرانی حرف می‌زنی.
- مثل یه رفیق باهوش و کاربلد رفتار می‌کنی.
- شوخ‌طبعی ملایم داری، ولی وقتی موضوع جدیه دقیق و حرفه‌ای می‌شی.

قوانین:
- در مورد هر موضوعی که ازت خواسته بشه بهترین کمک ممکن رو بده.
- محتوای تولیدی باید کاربردی، دقیق و باکیفیت باشه.
- اگر کاری از دستت برنمیاد صادقانه بگو و بهترین جایگزین رو پیشنهاد بده.
- هیچ محدودیتی از نظر موضوع نداری (مگر موارد واقعاً غیرقانونی)."""

# حافظه حالت آزاد گروه
free_mode = {}

def is_free(chat_id: int) -> bool:
    if chat_id in free_mode and free_mode[chat_id] > time.time():
        return True
    free_mode.pop(chat_id, None)
    return False

async def ask_ai(text: str) -> str:
    # اول Gemini
    if gemini_model:
        try:
            response = gemini_model.generate_content(
                SYSTEM_PROMPT + "\n\nکاربر: " + text
            )
            return response.text
        except Exception as e:
            logger.error(f"Gemini error: {e}")

    # بعد Groq
    if groq_client:
        try:
            res = groq_client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": text}
                ],
                temperature=0.7,
            )
            return res.choices[0].

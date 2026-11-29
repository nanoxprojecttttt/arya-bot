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
    gemini_model = genai.GenerativeModel("gemini-1.5-flash")

groq_client = None
if GROQ_API_KEY:
    groq_client = OpenAI(
        api_key=GROQ_API_KEY,
        base_url="https://api.groq.com/openai/v1"
    )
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

# حافظه حالت آزاد گروه (موقت)
free_mode = {}  # chat_id: زمان انقضا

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
            return res.choices[0].message.content
        except Exception as e:
            logger.error(f"Groq error: {e}")

    return "الان هر دو مدل مشکل دارن. یه کم دیگه امتحان کن."

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("سلام! من آریام 👋\nهر چی خواستی بپرس، کمکت می‌کنم.")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.message
    if not message or not message.text:
        return

    chat_id = message.chat.id
    user_id = message.from_user.id
    text = message.text.strip()
    is_private = message.chat.type == "private"
    is_owner = user_id == OWNER_ID

    # --- دستورات مخصوص مالک ---
    if is_owner:
        if "آزاد باش" in text:
            hours = 24
            match = re.search(r"(\d+)\s*ساعت", text)
            if match:
                hours = int(match.group(1))
            free_mode[chat_id] = time.time() + hours * 3600
            await message.reply_text(f"حله! تا {hours} ساعت در این گروه آزادم و به همه پیام‌ها جواب می‌دم.")
            return

        if "آزاد نباش" in text or "حالت عادی" in text:
            free_mode.pop(chat_id, None)
            await message.reply_text("باشه، برگشتم به حالت عادی.")
            return

    # --- تشخیص اینکه باید جواب بده یا نه ---
    should_reply = False
    if is_private:
        should_reply = True
    else:
        if is_free(chat_id):
            should_reply = True
        elif re.search(r"(^|\s)آریا(\s|$|[?!.,،])", text, re.IGNORECASE):
            should_reply = True
        elif message.reply_to_message and message.reply_to_message.from_user and message.reply_to_message.from_user.is_bot:
            should_reply = True

    if not should_reply:
        return

    await message.chat.send_action("typing")
    reply = await ask_ai(text)
    await message.reply_text(reply)

def main():
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN تنظیم نشده!")

    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    port = int(os.environ.get("PORT", 10000))
    webhook_url = os.getenv("WEBHOOK_URL")

    if webhook_url:
        logger.info(f"Starting webhook on {webhook_url}")
        app.run_webhook(
            listen="0.0.0.0",
            port=port,
            url_path="webhook",
            webhook_url=f"{webhook_url.rstrip('/')}/webhook"
        )
    else:
        logger.info("Starting polling...")
        app.run_polling()

if __name__ == "__main__":
    main()

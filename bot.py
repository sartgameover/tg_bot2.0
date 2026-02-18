import re
import asyncio
import os
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, ChatPermissions
from aiogram.enums import ChatType, ParseMode
from aiogram.client.default import DefaultBotProperties

# Отримуємо TOKEN з змінної середовища
TOKEN = os.getenv("BOT_TOKEN")
if not TOKEN:
    raise ValueError("BOT_TOKEN environment variable not set")

bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()

# Слова 18+
BAD_WORDS = ["sex", "porn", "xxx", "порно", "секс"]

# Спам патерни
SPAM_PATTERNS = [
    r"http[s]?://",   # посилання
    r"t\.me/",        # телеграм лінки
    r"@\w{5,}",       # згадки
]

# Трек порушень користувачів
user_violations = {}
MAX_VIOLATIONS = 3
MUTE_TIME = 10  # хвилин

@dp.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}))
async def moderate(message: Message):
    user_id = message.from_user.id
    content_type = "невідомий"

    # --- Видалення медіа ---
    if message.sticker:
        content_type = "стикер"
    elif message.photo:
        content_type = "фото"
    elif message.animation:
        content_type = "GIF"
    elif message.voice:
        content_type = "voice"
    elif message.video:
        content_type = "відео"
    elif message.document:
        content_type = "файл"

    if content_type != "невідомий":
        await safe_delete(message)
        await add_violation(user_id, message, content_type)
        return

    # --- Перевірка тексту ---
    if message.text:
        text = message.text.lower()

        # 18+
        if any(word in text for word in BAD_WORDS):
            await safe_delete(message)
            await add_violation(user_id, message, "18+ контент")
            return

        # Спам
        for pattern in SPAM_PATTERNS:
            if re.search(pattern, text):
                await safe_delete(message)
                await add_violation(user_id, message, "спам")
                return

async def safe_delete(message: Message):
    try:
        await message.delete()
    except Exception:
        pass  # ігноруємо помилки видалення

async def add_violation(user_id, message: Message, violation_type: str):
    user_violations.setdefault(user_id, 0)
    user_violations[user_id] += 1
    violations = user_violations[user_id]

    # --- Мут на 10 хв ---
    if violations < MAX_VIOLATIONS:
        try:
            await message.chat.restrict(
                user_id,
                permissions=ChatPermissions(can_send_messages=False),
                until_date=datetime.now() + timedelta(minutes=MUTE_TIME)
            )
        except Exception:
            pass

    # --- Бан (повне блокування) після MAX_VIOLATIONS ---
    elif violations >= MAX_VIOLATIONS:
        try:
            await message.chat.restrict(
                user_id,
                permissions=ChatPermissions(can_send_messages=False)  # повний бан
            )
            user_violations[user_id] = 0
        except Exception:
            pass

async def main():
    print("Бот запущено...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())

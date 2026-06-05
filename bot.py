import os
import asyncio
import logging
import regex as re

from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message
from aiogram.filters import CommandStart
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
BAN_USER = os.getenv("BAN_USER", "false").lower() == "true"
PROXY_URL = os.getenv("PROXY_URL", "http://185.218.3.221:3128")

logging.basicConfig(level=logging.INFO)

if not BOT_TOKEN:
    raise RuntimeError("Не найден BOT_TOKEN в .env")

session = AiohttpSession(proxy=PROXY_URL)

bot = Bot(
    token=BOT_TOKEN,
    session=session,
    default=DefaultBotProperties(parse_mode="HTML")
)

dp = Dispatcher()


# Символы, которые часто прилетают как скрытые/служебные
INVISIBLE_RE = r"[\s\u00a0\u034f\u061c\u115f\u1160\u17b4\u17b5\u180e\u2000-\u200f\u2028\u2029\u202a-\u202e\u2060-\u206f\u3164\ufe00-\ufe0f\ufeff]"


# Эмодзи, которые Telegram часто отправляет как большие анимированные emoji / dice
DICE_EMOJIS = {
    "🎲", "🎯", "🏀", "⚽", "🎳", "🎰",
    "❤️", "❤", "🔥", "❤️‍🔥", "❤‍🔥",
    "👍", "👎", "👏", "😍", "🥰", "😘",
}


def clean_text(text: str) -> str:
    if not text:
        return ""

    text = text.strip()

    # убираем пробелы, переносы, variation selector и невидимые символы
    text = re.sub(INVISIBLE_RE, "", text)

    return text


def count_symbols(text: str) -> int:
    """
    Считает видимые символы и эмодзи-кластеры.
    Например:
    😄 = 1
    ❤️ = 1
    ❤️‍🔥 = 1
    + = 1
    . = 1
    Пр = 2
    """
    text = clean_text(text)

    if not text:
        return 0

    symbols = re.findall(r"\X", text)
    return len(symbols)


def has_only_one_custom_emoji(message: Message) -> bool:
    """
    Проверка премиум-эмодзи Telegram.
    Они приходят как entity type custom_emoji.
    """
    text = message.text or message.caption or ""
    entities = message.entities or message.caption_entities or []

    if not entities:
        return False

    custom_emoji_count = 0

    for entity in entities:
        if entity.type == "custom_emoji":
            custom_emoji_count += 1

    if custom_emoji_count != 1:
        return False

    return count_symbols(text) == 1


def has_only_one_emoji_entity(message: Message) -> bool:
    """
    Дополнительная проверка для сообщений, где Telegram отдаёт эмодзи как entity.
    """
    text = message.text or message.caption or ""
    entities = message.entities or message.caption_entities or []

    if not text or not entities:
        return False

    # Если видимый текст = 1 символ/эмодзи-кластер и есть entity — удаляем
    return count_symbols(text) == 1


def is_big_telegram_emoji(message: Message) -> bool:
    """
    Ловит большие анимированные emoji Telegram.
    Некоторые из них приходят как message.dice.
    """
    if not message.dice:
        return False

    emoji = message.dice.emoji

    if emoji in DICE_EMOJIS:
        return True

    # На всякий случай: если dice вообще пришёл — считаем это одиночным emoji-спамом
    return True


def is_one_symbol_spam(message: Message) -> bool:
    text = message.text or message.caption or ""

    # большие анимированные эмодзи Telegram
    if is_big_telegram_emoji(message):
        return True

    # один стикер
    if message.sticker:
        return True

    # один премиум-эмодзи
    if has_only_one_custom_emoji(message):
        return True

    # entity с одним видимым символом
    if has_only_one_emoji_entity(message):
        return True

    # обычный один символ или обычный эмодзи
    if count_symbols(text) == 1:
        return True

    return False


@dp.message(CommandStart())
async def start(message: Message):
    await message.answer("Антиспам-бот работает ✅")


@dp.message(F.chat.type.in_({"group", "supergroup"}))
async def anti_spam(message: Message):
    if not message.from_user:
        return

    if message.from_user.is_bot:
        return

    # Логи нужны, чтобы увидеть, как Telegram присылает сложные эмодзи
    logging.info(f"TEXT={repr(message.text)}")
    logging.info(f"CAPTION={repr(message.caption)}")
    logging.info(f"DICE={message.dice}")
    logging.info(f"STICKER={message.sticker}")
    logging.info(f"ENTITIES={message.entities or message.caption_entities}")

    if is_one_symbol_spam(message):
        try:
            await message.delete()

            logging.info(
                f"Удалено сообщение от {message.from_user.id} "
                f"в чате {message.chat.id}"
            )

            if BAN_USER:
                await bot.ban_chat_member(
                    chat_id=message.chat.id,
                    user_id=message.from_user.id
                )

                logging.info(
                    f"Пользователь {message.from_user.id} забанен "
                    f"в чате {message.chat.id}"
                )

        except Exception as e:
            logging.error(f"Ошибка удаления/бана: {e}")


async def main():
    logging.info("Антиспам-бот запущен...")
    logging.info(f"Прокси: {PROXY_URL}")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())

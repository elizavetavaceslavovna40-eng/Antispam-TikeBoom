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


def clean_text(text: str) -> str:
    """
    Убираем только пробелы/переносы и невидимые пробельные символы.

    ВАЖНО:
    Не удаляем \\u200d и \\ufe0f, потому что эмодзи ❤️‍🔥 состоит из:
    сердце + variation selector + zero width joiner + огонь.
    Если удалить \\u200d/\\ufe0f до подсчёта, ❤️‍🔥 развалится на 2 символа
    и бот его не удалит.
    """
    if not text:
        return ""

    text = text.strip()

    # обычные пробелы, переносы, табы + невидимые пробельные символы
    text = re.sub(r"[\s\u00a0\u200b\u200c\u2060]", "", text)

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


def is_fire_heart(text: str) -> bool:
    """
    Отдельная страховка именно для сердца в огне.
    Telegram/телефоны иногда присылают его чуть разными Unicode-вариантами.
    """
    text = clean_text(text)

    fire_heart_variants = {
        "❤️‍🔥",
        "❤‍🔥",
        "❤️🔥",
        "❤🔥",
    }

    return text in fire_heart_variants


def has_only_one_custom_emoji(message: Message) -> bool:
    """
    Проверка премиум-эмодзи Telegram.
    Они приходят как entity type custom_emoji.
    """
    text = message.text or message.caption or ""
    entities = message.entities or message.caption_entities or []

    if not text or not entities:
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
    Дополнительная проверка: иногда Telegram отдаёт эмодзи как entity.
    Если в сообщении один видимый эмодзи/символ и есть entity — удаляем.
    """
    text = message.text or message.caption or ""
    entities = message.entities or message.caption_entities or []

    if not text or not entities:
        return False

    return count_symbols(text) == 1


def is_big_telegram_emoji(message: Message) -> bool:
    """
    Большие анимированные Telegram-эмодзи могут приходить как message.dice.
    """
    return message.dice is not None


def is_one_symbol_spam(message: Message) -> bool:
    text = message.text or message.caption or ""

    # большое анимированное Telegram-эмодзи
    if is_big_telegram_emoji(message):
        return True

    # один стикер
    if message.sticker:
        return True

    # страховка конкретно для ❤️‍🔥
    if is_fire_heart(text):
        return True

    # один премиум-эмодзи
    if has_only_one_custom_emoji(message):
        return True

    # entity с одним видимым символом/эмодзи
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

    # Логи оставила специально, чтобы было видно, как Telegram присылает спорные эмодзи
    logging.info(
        "Проверка сообщения: "
        f"text={repr(message.text)}, "
        f"caption={repr(message.caption)}, "
        f"dice={message.dice is not None}, "
        f"sticker={message.sticker is not None}, "
        f"entities={message.entities or message.caption_entities}"
    )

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

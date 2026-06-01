import os
import asyncio
import regex as re

from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message
from aiogram.filters import CommandStart
from aiogram.client.default import DefaultBotProperties

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
BAN_USER = os.getenv("BAN_USER", "false").lower() == "true"

bot = Bot(
    token=BOT_TOKEN,
    default=DefaultBotProperties(parse_mode="HTML")
)

dp = Dispatcher()


def clean_text(text: str) -> str:
    if not text:
        return ""

    text = text.strip()

    # Убираем пробелы, переносы и невидимые символы
    text = re.sub(r"[\s\u200b\u200c\u200d\ufe0f]", "", text)

    return text


def count_symbols(text: str) -> int:
    """
    Считает видимые символы и эмодзи.
    Например:
    😄 = 1
    ❤️ = 1
    ❤️‍🔥 = 1
    + = 1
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


def is_one_symbol_spam(message: Message) -> bool:
    text = message.text or message.caption or ""

    # обычный 1 символ или обычный эмодзи
    if count_symbols(text) == 1:
        return True

    # премиум эмодзи
    if has_only_one_custom_emoji(message):
        return True

    # один стикер
    if message.sticker:
        return True

    return False


@dp.message(CommandStart())
async def start(message: Message):
    await message.answer("Антиспам-бот работает ✅")


@dp.message(F.chat.type.in_({"group", "supergroup"}))
async def anti_spam(message: Message):
    if is_one_symbol_spam(message):
        try:
            await message.delete()
            print(f"Удалено сообщение от {message.from_user.id}")

            if BAN_USER and message.from_user:
                await bot.ban_chat_member(
                    chat_id=message.chat.id,
                    user_id=message.from_user.id
                )
                print(f"Пользователь {message.from_user.id} забанен")

        except Exception as e:
            print(f"Ошибка удаления/бана: {e}")


async def main():
    print("Антиспам-бот запущен...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())

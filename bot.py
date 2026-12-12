import asyncio
import html
import os
import random
import time
from datetime import datetime, timedelta, timezone

import aiohttp
from aiogram import Bot, Dispatcher, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ChatMemberStatus, ParseMode
from aiogram.filters import Command, CommandObject
from aiogram.types import ChatPermissions, Message

TOKEN = os.environ["BOT_TOKEN"]
HUG_COOLDOWN = 15 * 60  # 15 минут

router = Router()
last_hug: dict[tuple[int, int], float] = {}

MILOTA = [
    "Коната засыпает над играми, а Тсукаса снова уронила печенье 🍪",
    "Кагами ворчит «я не цундере!», но сама краснеет 💢💕",
    "Миюки улыбается и рассказывает что-то умное, а все кивают 🌸",
    "Коната: «Давай ещё одну серию, ну пожалуйста~» 🎮",
    "Тсукаса обнимает подушку и мило зевает 😴",
    "Кагами в тайне купила то же, что и Конате понравилось 🙈",
    "Чоколя-корнет — это жизнь! 🥐 (с) Коната",
]


def mention(user) -> str:
    return f'<a href="tg://user?id={user.id}">{html.escape(user.full_name)}</a>'


async def is_admin(m: Message) -> bool:
    member = await m.bot.get_chat_member(m.chat.id, m.from_user.id)
    return member.status in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR)


# ---------- Основное ----------
@router.message(Command("start", "help"))
async def start(m: Message):
    await m.answer(
        "Привет! Я фан-бот Lucky Star ⭐\n\n"
        "/milota — милота дня\n"
        "/hug — обнять человека (ответом на сообщение или /hug @ник), раз в 15 минут\n"
        "/sfw — случайный арт Lucky Star\n"
        "/coin — орёл или решка\n"
        "/dice — кубик\n\n"
        "Для админов (ответом на сообщение):\n"
        "/ban, /unban, /mute [минуты], /unmute"
    )


@router.message(Command("milota"))
async def milota(m: Message):
    await m.answer(random.choice(MILOTA))


@router.message(Command("hug"))
async def hug(m: Message, command: CommandObject):
    key = (m.chat.id, m.from_user.id)
    left = HUG_COOLDOWN - (time.time() - last_hug.get(key, 0))
    if left > 0:
        await m.reply(f"Обнимашки перезаряжаются 🤗 Подожди ещё {int(left // 60) + 1} мин.")
        return

    if m.reply_to_message:
        target = mention(m.reply_to_message.from_user)
    elif command.args:
        target = html.escape(command.args.strip())
    else:
        await m.reply("Ответь на сообщение человека или напиши /hug @ник")
        return

    last_hug[key] = time.time()
    await m.answer(f"🤗 {mention(m.from_user)} крепко обнимает {target}!")


@router.message(Command("sfw"))
async def sfw(m: Message):
    url = "https://safebooru.donmai.us/posts/random.json?tags=lucky_star"
    headers = {"User-Agent": "LuckyStarBot/1.0"}
    async with aiohttp.ClientSession(headers=headers) as session:
        for _ in range(5):
            try:
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=15)) as r:
                    data = await r.json()
                if data.get("file_ext") in ("jpg", "jpeg", "png", "webp"):
                    img = data.get("large_file_url") or data.get("file_url")
                    if img:
                        await m.answer_photo(img, caption="⭐ Lucky Star")
                        return
            except Exception:
                pass
    await m.reply("Не получилось достать арт, попробуй ещё раз 😢")


# ---------- Мини-игры ----------
@router.message(Command("coin"))
async def coin(m: Message):
    await m.reply(random.choice(["🦅 Орёл!", "🪙 Решка!"]))


@router.message(Command("dice"))
async def dice(m: Message):
    await m.answer_dice()


# ---------- Модерация ----------
async def mod_guard(m: Message) -> bool:
    if m.chat.type == "private":
        await m.reply("Это работает только в группах.")
        return False
    if not await is_admin(m):
        await m.reply("Только для админов.")
        return False
    if not m.reply_to_message:
        await m.reply("Ответь командой на сообщение человека.")
        return False
    return True


@router.message(Command("ban"))
async def ban(m: Message):
    if not await mod_guard(m):
        return
    user = m.reply_to_message.from_user
    try:
        await m.bot.ban_chat_member(m.chat.id, user.id)
        await m.answer(f"🔨 {mention(user)} забанен.")
    except Exception as e:
        await m.reply(f"Не вышло: {html.escape(str(e))}")


@router.message(Command("unban"))
async def unban(m: Message):
    if not await mod_guard(m):
        return
    user = m.reply_to_message.from_user
    try:
        await m.bot.unban_chat_member(m.chat.id, user.id, only_if_banned=True)
        await m.answer(f"✅ {mention(user)} разбанен.")
    except Exception as e:
        await m.reply(f"Не вышло: {html.escape(str(e))}")


@router.message(Command("mute"))
async def mute(m: Message, command: CommandObject):
    if not await mod_guard(m):
        return
    minutes = 60
    if command.args and command.args.split()[0].isdigit():
        minutes = int(command.args.split()[0])
    user = m.reply_to_message.from_user
    until = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    try:
        await m.bot.restrict_chat_member(
            m.chat.id, user.id,
            permissions=ChatPermissions(can_send_messages=False),
            until_date=until,
        )
        await m.answer(f"🔇 {mention(user)} в муте на {minutes} мин.")
    except Exception as e:
        await m.reply(f"Не вышло: {html.escape(str(e))}")


@router.message(Command("unmute"))
async def unmute(m: Message):
    if not await mod_guard(m):
        return
    user = m.reply_to_message.from_user
    try:
        await m.bot.restrict_chat_member(
            m.chat.id, user.id,
            permissions=ChatPermissions(
                can_send_messages=True,
                can_send_audios=True,
                can_send_documents=True,
                can_send_photos=True,
                can_send_videos=True,
                can_send_video_notes=True,
                can_send_voice_notes=True,
                can_send_polls=True,
                can_send_other_messages=True,
                can_add_web_page_previews=True,
            ),
        )
        await m.answer(f"🔊 {mention(user)} снова может писать.")
    except Exception as e:
        await m.reply(f"Не вышло: {html.escape(str(e))}")


async def main():
    bot = Bot(TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    dp.include_router(router)
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())

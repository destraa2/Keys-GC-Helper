from __future__ import annotations
import os
import re
from datetime import datetime

from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command
from aiogram.utils.keyboard import InlineKeyboardBuilder
from dotenv import load_dotenv

from db import DB
from licensing import make_token

load_dotenv()

BOT_TOKEN = (os.environ.get("BOT_TOKEN") or "").strip()
ADMIN_ID = int((os.environ.get("ADMIN_ID") or "0").strip() or 0)

CARD_NUMBER = (os.environ.get("CARD_NUMBER") or "").strip()
PRICE = int((os.environ.get("PRICE") or "0").strip() or 0)

PRIVATE_KEY_B64 = (os.environ.get("PRIVATE_KEY_B64") or "").strip()

if not BOT_TOKEN:
    raise SystemExit("BOT_TOKEN is missing")
if not ADMIN_ID:
    raise SystemExit("ADMIN_ID is missing")
if not PRIVATE_KEY_B64:
    raise SystemExit("PRIVATE_KEY_B64 is missing (run gen_keys.py and put it into .env)")

db = DB("bot.sqlite")

bot = Bot(BOT_TOKEN)
dp = Dispatcher()


# ---------- Helpers ----------
def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def user_tag(msg: Message) -> str:
    u = msg.from_user
    if not u:
        return "unknown"
    if u.username:
        return f"@{u.username}"
    return (u.full_name or "").strip() or str(u.id)


def main_menu_kb():
    kb = InlineKeyboardBuilder()
    kb.button(text="🛒 Купить ключ", callback_data="buy")
    kb.button(text="📘 Как активировать ключ", callback_data="howto")
    kb.button(text="💛 Поддержать автора", callback_data="donate")
    kb.adjust(1, 1, 1)
    return kb.as_markup()


def admin_action_kb(req_id: int):
    kb = InlineKeyboardBuilder()
    kb.button(text="✅ Подтвердить оплату", callback_data=f"approve:{req_id}")
    kb.button(text="❌ Отклонить", callback_data=f"reject:{req_id}")
    kb.adjust(1, 1)
    return kb.as_markup()


def is_hwid_valid(hwid: str) -> bool:
    hwid = (hwid or "").strip()
    return bool(re.fullmatch(r"[A-Za-z0-9\-_]{6,80}", hwid))


# ---------- Start / Menu ----------
@dp.message(Command("start"))
async def cmd_start(message: Message):
    text = (
        "Привет! Здесь можно купить лицензию и получить токен для активации программы.\n\n"
        "Выбери действие:"
    )
    await message.answer(text, reply_markup=main_menu_kb())


@dp.callback_query(F.data == "howto")
async def cb_howto(call: CallbackQuery):
    await call.answer()
    txt = (
        "📘 *Как активировать ключ*\n\n"
        "1) Открой программу на ПК\n"
        "2) Скопируй HWID (он показывается в окне активации)\n"
        "3) В этом боте нажми *Купить ключ* и отправь HWID\n"
        "4) После подтверждения оплаты я пришлю токен вида `AAA.BBB`\n"
        "5) Вставь токен в программу и нажми *Активировать*\n\n"
        "⚠️ Токен привязан к твоему HWID - на другом ПК не работает."
    )
    await call.message.answer(txt, parse_mode="Markdown")


@dp.callback_query(F.data == "buy")
async def cb_buy(call: CallbackQuery):
    await call.answer()

    lic = db.get_license_by_user(call.from_user.id)
    if lic and lic.status == "active":
        await call.message.answer(
            "✅ У тебя уже есть активная лицензия.\n\n"
            f"HWID: `{lic.hwid}`\n"
            "Если нужно перевыпустить токен - напиши администратору.",
            parse_mode="Markdown",
        )
        return

    if db.has_pending_request(call.from_user.id):
        await call.message.answer("⏳ У тебя уже есть заявка в ожидании. Дождись подтверждения админа.")
        return

    txt = (
        "🛒 *Покупка ключа*\n\n"
        f"Цена: *{PRICE}* ₽\n"
        f"Переводить сюда: `{CARD_NUMBER}`\n\n"
        "Дальше отправь *свой HWID* одним сообщением.\n"
        "Пример: `HWID: A1B2C3D4E5F6...`\n"
    )
    await call.message.answer(txt, parse_mode="Markdown")


@dp.callback_query(F.data == "donate")
async def cb_donate(call: CallbackQuery):
    await call.answer()
    await call.message.answer(
        "💛 Поддержать автора\n\n"
        "Напиши сумму одним сообщением (например: `100` или `250`).\n"
        "Я отправлю реквизиты и создам заявку, а админ увидит кто поддержал.",
        parse_mode="Markdown",
    )


# ---------- Donate flow ----------
@dp.message(F.text.regexp(r"^\s*\d{1,6}\s*$"))
async def msg_amount(message: Message):
    amount = int(message.text.strip())
    if amount <= 0:
        return

    tag = user_tag(message)
    req_id = db.create_request(
        user_id=message.from_user.id,
        username=tag,
        hwid="DONATE",
        amount=amount,
        created_at=now_str(),
        note="donate",
    )

    await message.answer(
        "💛 Спасибо! Вот реквизиты для поддержки:\n\n"
        f"Карта: `{CARD_NUMBER}`\n"
        f"Сумма: *{amount}* ₽\n\n"
        "После перевода админ увидит твою поддержку ✅",
        parse_mode="Markdown",
        reply_markup=main_menu_kb(),
    )

    await bot.send_message(
        ADMIN_ID,
        f"💛 Донат-заявка #{req_id}\n"
        f"От: {tag} (id={message.from_user.id})\n"
        f"Сумма: {amount}\n"
        f"Время: {now_str()}",
    )


# ---------- HWID handler for purchase ----------
# ✅ ВАЖНО: игнорируем команды, чтобы /revoke и другие работали
@dp.message(F.text & ~F.text.startswith("/"))
async def msg_text_router(message: Message):
    text = (message.text or "").strip()

    # Покупка: ожидаем HWID в формате "HWID: ..."
    m = re.match(r"^\s*HWID\s*:\s*(.+?)\s*$", text, flags=re.IGNORECASE)
    if not m:
        if is_hwid_valid(text) and not text.isdigit():
            hwid = text
        else:
            return
    else:
        hwid = m.group(1).strip()

    if not is_hwid_valid(hwid):
        await message.answer(
            "❌ HWID выглядит некорректно.\n"
            "Пришли HWID одной строкой (буквы/цифры/дефисы), пример:\n"
            "`HWID: A1B2C3D4E5F6...`",
            parse_mode="Markdown",
        )
        return

    exist = db.get_license_by_hwid(hwid)
    if exist and exist.status == "active":
        await message.answer(
            "❌ На этот HWID уже выдана активная лицензия.\n"
            "Если это твой ПК и нужен перевыпуск - напиши администратору.",
        )
        return

    if db.has_pending_request(message.from_user.id):
        await message.answer("⏳ У тебя уже есть заявка в ожидании. Дождись подтверждения админа.")
        return

    tag = user_tag(message)
    req_id = db.create_request(
        user_id=message.from_user.id,
        username=tag,
        hwid=hwid,
        amount=PRICE,
        created_at=now_str(),
        note="buy",
    )

    await message.answer(
        "✅ Заявка создана.\n\n"
        f"Цена: {PRICE} ₽\n"
        f"Карта: {CARD_NUMBER}\n\n"
        "Сделай перевод и ожидай подтверждение администратора.\n"
        "Как только админ подтвердит - я пришлю токен.",
        reply_markup=main_menu_kb(),
    )

    await bot.send_message(
        ADMIN_ID,
        f"🛒 Заявка на покупку #{req_id}\n"
        f"От: {tag} (id={message.from_user.id})\n"
        f"HWID: {hwid}\n"
        f"Сумма: {PRICE}\n"
        f"Время: {now_str()}",
        reply_markup=admin_action_kb(req_id),
    )


# ---------- Admin approve / reject ----------
@dp.callback_query(F.data.startswith("approve:"))
async def cb_approve(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        await call.answer("Нет доступа", show_alert=True)
        return

    req_id = int(call.data.split(":", 1)[1])
    req = db.get_request(req_id)
    if not req:
        await call.answer("Заявка не найдена", show_alert=True)
        return
    if req.status != "pending":
        await call.answer("Заявка уже обработана", show_alert=True)
        return

    if req.note == "donate" or req.hwid == "DONATE":
        db.set_request_status(req_id, "approved")
        await call.answer("Ок")
        await call.message.edit_text((call.message.text or "") + "\n\n✅ Донат подтверждён.")
        await bot.send_message(req.user_id, "💛 Донат подтверждён. Спасибо за поддержку!")
        return

    exist = db.get_license_by_hwid(req.hwid)
    if exist and exist.status == "active":
        db.set_request_status(req_id, "rejected")
        await call.answer("На этот HWID уже есть лицензия", show_alert=True)
        await call.message.edit_text((call.message.text or "") + "\n\n❌ Уже есть активная лицензия на HWID.")
        await bot.send_message(req.user_id, "❌ На этот HWID уже выдана лицензия. Напиши админу, если нужна помощь.")
        return

    token = make_token(PRIVATE_KEY_B64, req.hwid, extra={"uid": req.user_id})
    db.upsert_license(req.user_id, req.username, req.hwid, token, now_str())
    db.set_request_status(req_id, "approved")

    await call.answer("Подтверждено")
    await call.message.edit_text((call.message.text or "") + "\n\n✅ Оплата подтверждена. Токен выдан пользователю.")

    await bot.send_message(
        req.user_id,
        "✅ Оплата подтверждена!\n\n"
        "Вот твой токен (вставь в программу):\n"
        f"`{token}`\n\n"
        "⚠️ Токен привязан к твоему HWID.",
        parse_mode="Markdown",
        reply_markup=main_menu_kb(),
    )


@dp.callback_query(F.data.startswith("reject:"))
async def cb_reject(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        await call.answer("Нет доступа", show_alert=True)
        return

    req_id = int(call.data.split(":", 1)[1])
    req = db.get_request(req_id)
    if not req:
        await call.answer("Заявка не найдена", show_alert=True)
        return
    if req.status != "pending":
        await call.answer("Заявка уже обработана", show_alert=True)
        return

    db.set_request_status(req_id, "rejected")
    await call.answer("Отклонено")
    await call.message.edit_text((call.message.text or "") + "\n\n❌ Отклонено.")
    await bot.send_message(req.user_id, "❌ Заявка отклонена. Если это ошибка - напиши администратору.")


# ---------- Admin commands ----------
@dp.message(Command("revoke"))
async def cmd_revoke(message: Message):
    if message.from_user.id != ADMIN_ID:
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Использование: /revoke HWID")
        return
    hwid = parts[1].strip()
    ok = db.revoke_hwid(hwid)
    await message.answer("✅ Отозвано" if ok else "❌ Не найдено")

@dp.message(Command("clear_pending"))
async def cmd_clear_pending(message: Message):
    if message.from_user.id != ADMIN_ID:
        return

    # очистить pending заявки ТОЛЬКО для админа (тебя)
    n = db.clear_pending_by_user(message.from_user.id)
    await message.answer(f"✅ Удалено pending-заявок: {n}")


@dp.message(Command("resetme"))
async def cmd_resetme(message: Message):
    """Админ сбрасывает СВОЮ привязку (если потерял/сменил HWID)."""
    if message.from_user.id != ADMIN_ID:
        return
    lic = db.get_license_by_user(message.from_user.id)
    if not lic or lic.status != "active":
        await message.answer("У тебя нет активной лицензии — сбрасывать нечего.")
        return
    ok = db.revoke_hwid(lic.hwid)
    await message.answer("✅ Твоя привязка сброшена." if ok else "❌ Не удалось сбросить (не найдено).")


@dp.message(Command("rebind"))
async def cmd_rebind(message: Message):
    """
    Админ: перевязать СВОЮ лицензию на новый HWID и сразу выдать новый токен.
    Использование: /rebind NEW_HWID
    """
    if message.from_user.id != ADMIN_ID:
        return

    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Использование: /rebind NEW_HWID")
        return

    new_hwid = parts[1].strip()
    if not is_hwid_valid(new_hwid):
        await message.answer("❌ Новый HWID некорректный. Пришли буквы/цифры/дефисы, 6..80 символов.")
        return

    # если уже есть активная лицензия на новый HWID — не даём
    exist = db.get_license_by_hwid(new_hwid)
    if exist and exist.status == "active":
        await message.answer("❌ На этот HWID уже есть активная лицензия.")
        return

    # отзываем старую (если была)
    old = db.get_license_by_user(message.from_user.id)
    if old and old.status == "active":
        db.revoke_hwid(old.hwid)

    # выдаём новую
    token = make_token(PRIVATE_KEY_B64, new_hwid, extra={"uid": message.from_user.id})
    db.upsert_license(message.from_user.id, user_tag(message), new_hwid, token, now_str())

    await message.answer(
        "✅ Перевязал на новый HWID и выдал новый токен:\n"
        f"`{token}`\n\n"
        f"HWID: `{new_hwid}`",
        parse_mode="Markdown"
    )


@dp.message(Command("my"))
async def cmd_my(message: Message):
    lic = db.get_license_by_user(message.from_user.id)
    if not lic or lic.status != "active":
        await message.answer("Нет активной лицензии.")
        return
    await message.answer(
        "✅ Твоя лицензия:\n"
        f"HWID: `{lic.hwid}`\n"
        "Токен уже выдавался. Если потерял - напиши админу.",
        parse_mode="Markdown",
    )


async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())

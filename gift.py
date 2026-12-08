import os
from aiogram import F, Router, Bot
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State

import config
from database import db, sql
from balance import FillBalance
from otzif import send_otzif

router = Router()

# =========================
# SOZLAMALAR
# =========================
# Format: "Tugma matni": {"name": "Nomi", "stars": Stars_soni, "price": Narx_som}
GIFTS = {
    "💝 Yurak · 15 Stars · 3 000 so'm": {"name": "Yurak", "stars": 15, "price": 3_000},
    "🧸 Ayiqcha · 15 Stars · 3 000 so'm": {"name": "Ayiqcha", "stars": 15, "price": 3_000},
    "🎁 Sovg'a · 25 Stars · 5 000 so'm": {"name": "Sovg'a", "stars": 25, "price": 5_000},
    "🌹 Atirgul · 25 Stars · 5 000 so'm": {"name": "Atirgul", "stars": 25, "price": 5_000},
    "🎂 Tort · 50 Stars · 10 000 so'm": {"name": "Tort", "stars": 50, "price": 10_000},
    "💐 Gul · 50 Stars · 10 000 so'm": {"name": "Gul", "stars": 50, "price": 10_000},
    "🚀 Raketa · 50 Stars · 10 000 so'm": {"name": "Raketa", "stars": 50, "price": 10_000},
    "🍾 Shampan · 50 Stars · 10 000 so'm": {"name": "Shampan", "stars": 50, "price": 10_000},
    "🏆 Final · 100 Stars · 20 000 so'm": {"name": "Final", "stars": 100, "price": 20_000},
    "💍 Uzuk · 100 Stars · 20 000 so'm": {"name": "Uzuk", "stars": 100, "price": 20_000},
    "💎 Olmos · 100 Stars · 20 000 so'm": {"name": "Olmos", "stars": 100, "price": 20_000},
}


def get_admin_ids() -> list[int]:
    ids: list[int] = []
    for attr in ("ADMIN_ID", "ADMINS", "ADMIN_IDS", "ADMIN"):
        val = getattr(config, attr, None)
        if isinstance(val, int) and val > 0:
            ids.append(val)
        elif isinstance(val, (list, tuple, set)):
            for item in val:
                if isinstance(item, int) and item > 0:
                    ids.append(item)
                elif isinstance(item, str) and item.isdigit():
                    ids.append(int(item))
        elif isinstance(val, str) and val.isdigit():
            ids.append(int(val))

    env_val = os.getenv("ADMIN_ID", "").strip()
    if env_val.isdigit() and int(env_val) > 0:
        ids.append(int(env_val))

    return list(dict.fromkeys(ids))


# =========================
# FSM HOLATLARI
# =========================
class GiftStates(StatesGroup):
    waiting_for_username = State()
    waiting_for_gift = State()
    waiting_for_confirm = State()


# =========================
# KLAVIATURALAR
# =========================
def get_username_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="👤 O'zim uchun")],
            [KeyboardButton(text="🔙 Orqaga")],
        ],
        resize_keyboard=True,
    )


def get_gifts_keyboard() -> ReplyKeyboardMarkup:
    rows = [[KeyboardButton(text=label)] for label in GIFTS.keys()]
    rows.append([KeyboardButton(text="🔙 Orqaga")])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def get_back_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🔙 Orqaga")],
        ],
        resize_keyboard=True,
    )


def get_confirm_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="✅ Tasdiqlash")],
            [KeyboardButton(text="❌ Bekor qilish")],
        ],
        resize_keyboard=True,
    )


def get_main_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text="🛒 BULL PM XARID"),
                KeyboardButton(text="🎮 PUBG UC XARID"),
            ],
            [
                KeyboardButton(text="⭐ Stars"),
                KeyboardButton(text="🎁 Gift"),
            ],
            [
                KeyboardButton(text="💎 Premium"),
                KeyboardButton(text="💰 Balansni to'ldirish"),
            ],
            [
                KeyboardButton(text="👤 Profil"),
                KeyboardButton(text="📞 Qo'llab-quvvatlash"),
            ],
        ],
        resize_keyboard=True,
    )


def format_sum(amount: int) -> str:
    return f"{amount:,}".replace(",", " ") + " so'm"


# =========================
# BAZA FUNKSIYALARI
# =========================
def get_balance_sync(user_id: int) -> int:
    sql.execute("SELECT balance FROM users WHERE id = ?", (user_id,))
    row = sql.fetchone()
    return int(row[0]) if row and row[0] is not None else 0


def deduct_balance_sync(user_id: int, amount: int) -> bool:
    current = get_balance_sync(user_id)
    if current < amount:
        return False
    sql.execute(
        """
        UPDATE users
        SET balance = balance - ?,
            total = total + ?,
            orders = orders + 1
        WHERE id = ?
        """,
        (amount, amount, user_id),
    )
    db.commit()
    return True


# =========================
# 1-BOSQICH: GIFT BO'LIMI
# =========================
@router.message(F.text == "🎁 Gift")
async def gift_start(message: Message, state: FSMContext):
    await state.clear()
    await state.set_state(GiftStates.waiting_for_username)
    await message.answer(
        "🎁 <b>Gift xarid qilish</b>\n\n"
        "Gift yuborilishi kerak bo'lgan foydalanuvchi username'ini kiriting:\n"
        "📍 Misol: <code>@sigma_okela</code>",
        reply_markup=get_username_keyboard(),
        parse_mode="HTML",
    )


# =========================
# 2-BOSQICH: USERNAME QABUL QILISH
# =========================
@router.message(GiftStates.waiting_for_username)
async def gift_receive_username(message: Message, state: FSMContext):
    text = (message.text or "").strip()

    if text == "🔙 Orqaga":
        await state.clear()
        await message.answer(
            "🏠 Bosh menyu",
            reply_markup=get_main_menu_keyboard(),
        )
        return

    if text == "👤 O'zim uchun":
        if message.from_user and message.from_user.username:
            recipient = f"@{message.from_user.username}"
        else:
            await message.answer(
                "⚠️ Profilingizda <b>@username</b> ko'rsatilmagan.\n"
                "Iltimos, qabul qiluvchi <code>@username</code> ni qo'lda kiriting (masalan: <code>@sigma_okela</code>):",
                reply_markup=get_back_keyboard(),
                parse_mode="HTML",
            )
            return
    else:
        if not text.startswith("@") or len(text) < 2 or " " in text:
            await message.answer(
                "⚠️ Username <code>@</code> bilan boshlanishi kerak.\n"
                "Misol: <code>@sigma_okela</code>",
                reply_markup=get_username_keyboard(),
                parse_mode="HTML",
            )
            return
        recipient = text

    await state.update_data(recipient_username=recipient)
    await state.set_state(GiftStates.waiting_for_gift)

    await message.answer(
        f"🎁 <b>Kerakli giftni tanlang:</b>\n\n"
        f"👤 Qabul qiluvchi: <b>{recipient}</b>",
        reply_markup=get_gifts_keyboard(),
        parse_mode="HTML",
    )


# =========================
# 3-BOSQICH: GIFT TANLASH VA TASDIQLASHGA YUBORISH
# =========================
@router.message(GiftStates.waiting_for_gift)
async def gift_receive_choice(message: Message, state: FSMContext):
    text = (message.text or "").strip()

    if text == "🔙 Orqaga":
        await state.set_state(GiftStates.waiting_for_username)
        await message.answer(
            "🎁 <b>Gift xarid qilish</b>\n\n"
            "Gift yuborilishi kerak bo'lgan foydalanuvchi username'ini kiriting:\n"
            "📍 Misol: <code>@sigma_okela</code>",
            reply_markup=get_username_keyboard(),
            parse_mode="HTML",
        )
        return

    if text not in GIFTS:
        await message.answer(
            "⚠️ Iltimos, pastdagi gift tugmalaridan birini tanlang.",
            reply_markup=get_gifts_keyboard(),
        )
        return

    gift_info = GIFTS[text]
    gift_name = gift_info["name"]
    stars_count = int(gift_info["stars"])
    total_price = int(gift_info["price"])

    data = await state.get_data()
    recipient = data.get("recipient_username", "@unknown")
    user_id = message.from_user.id
    balance = get_balance_sync(user_id)

    if balance < total_price:
        needed = total_price - balance
        await state.set_state(FillBalance.amount)
        await message.answer(
            f"⚠️ <b>Balans yetmayabdi!</b> To'ldirish bo'limiga o'tkazamiz.\n\n"
            f"👤 Qabul qiluvchi: <b>{recipient}</b>\n"
            f"🎁 Gift: <b>{gift_name}</b> ({stars_count} ⭐)\n"
            f"💸 Narxi: <b>{format_sum(total_price)}</b>\n"
            f"💰 Balansingiz: <b>{format_sum(balance)}</b>\n"
            f"💳 Yana kerak: <b>{format_sum(needed)}</b>\n\n"
            f"💰 To'ldirmoqchi bo'lgan summani kiriting:",
            reply_markup=get_back_keyboard(),
            parse_mode="HTML",
        )
        return

    await state.update_data(
        gift_label=text,
        gift_name=gift_name,
        stars_count=stars_count,
        total_price=total_price,
    )
    await state.set_state(GiftStates.waiting_for_confirm)

    await message.answer(
        "🧾 <b>Buyurtmani tasdiqlang</b>\n\n"
        f"👤 Qabul qiluvchi: <b>{recipient}</b>\n"
        f"🎁 Gift: <b>{gift_name}</b> ({stars_count} ⭐)\n"
        f"💸 Jami to'lov: <b>{format_sum(total_price)}</b>\n"
        f"💰 Joriy balansingiz: <b>{format_sum(balance)}</b>\n\n"
        "Xaridni tasdiqlaysizmi?",
        reply_markup=get_confirm_keyboard(),
        parse_mode="HTML",
    )


# =========================
# 4-BOSQICH: TASDIQLASH YOKI BEKOR QILISH
# =========================
@router.message(GiftStates.waiting_for_confirm)
async def gift_confirm(message: Message, state: FSMContext, bot: Bot):
    text = (message.text or "").strip()

    if text == "❌ Bekor qilish":
        await state.clear()
        await message.answer(
            "❌ Gift xaridi bekor qilindi.",
            reply_markup=get_main_menu_keyboard(),
        )
        return

    if text != "✅ Tasdiqlash":
        await message.answer(
            "⚠️ Iltimos, pastdagi tugmalardan birini tanlang: "
            "<b>✅ Tasdiqlash</b> yoki <b>❌ Bekor qilish</b>.",
            reply_markup=get_confirm_keyboard(),
            parse_mode="HTML",
        )
        return

    data = await state.get_data()
    recipient = data.get("recipient_username", "@unknown")
    gift_name = data.get("gift_name", "Sovg'a")
    stars_count = int(data.get("stars_count", 0))
    total_price = int(data.get("total_price", 0))
    user_id = message.from_user.id
    buyer_username = (
        f"@{message.from_user.username}"
        if message.from_user and message.from_user.username
        else "yo'q"
    )

    balance = get_balance_sync(user_id)
    if balance < total_price:
        needed = total_price - balance
        await state.set_state(FillBalance.amount)
        await message.answer(
            f"⚠️ <b>Balans yetmayabdi!</b> To'ldirish bo'limiga o'tkazamiz.\n\n"
            f"💳 Yana kerak: <b>{format_sum(needed)}</b>\n"
            f"💰 To'ldirmoqchi bo'lgan summani kiriting:",
            reply_markup=get_back_keyboard(),
            parse_mode="HTML",
        )
        return

    deducted = deduct_balance_sync(user_id, total_price)
    if not deducted:
        await message.answer(
            "⚠️ Balansdan mablag' yechishda xatolik yuz berdi.",
            reply_markup=get_confirm_keyboard(),
        )
        return

    await state.clear()
    new_balance = get_balance_sync(user_id)

    await send_otzif(
        bot=bot,
        user_id=user_id,
        username=message.from_user.username if message.from_user else "",
        product_name=f"{gift_name} -> {recipient}",
        count=stars_count,
        total=total_price,
        product_type="GIFT",
    )

    admin_text = (
        "🎁 <b>Yangi Gift buyurtmasi!</b>\n\n"
        f"👤 Qabul qiluvchi: <code>{recipient}</code>\n"
        f"🎀 Gift: <b>{gift_name}</b> ({stars_count} ⭐)\n"
        f"💵 Summa: <b>{format_sum(total_price)}</b>\n"
        f"🛒 Xaridor: {buyer_username} (ID: <code>{user_id}</code>)"
    )
    for admin_id in get_admin_ids():
        try:
            await bot.send_message(chat_id=admin_id, text=admin_text, parse_mode="HTML")
        except Exception:
            pass

    await message.answer(
        f"✅ <b>Buyurtma muvaffaqiyatli qabul qilindi!</b>\n\n"
        f"👤 Qabul qiluvchi: <b>{recipient}</b>\n"
        f"🎁 Gift: <b>{gift_name}</b> ({stars_count} ⭐)\n"
        f"💸 Yechildi: <b>{format_sum(total_price)}</b>\n"
        f"💰 Yangi balans: <b>{format_sum(new_balance)}</b>\n\n"
        f"⏳ Gift tez orada yuboriladi.",
        reply_markup=get_main_menu_keyboard(),
        parse_mode="HTML",
    )
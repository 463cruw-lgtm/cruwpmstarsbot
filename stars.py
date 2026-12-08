import os
import aiohttp
from aiogram import F, Router, Bot
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State

from database import db, sql
from balance import FillBalance
from otzif import send_otzif
from star_price import get_price_per_star, calc_stars_total

router = Router()

# =========================
# SOZLAMALAR
# =========================
MIN_STARS = 50
MAX_STARS = 1_000_000

FRAGMENT_API_URL = "https://fragment-api.uz/api/v1/stars/buy"
# API kalitni muhit o'zgaruvchisidan oladi; xohlasangiz ikkinchi argument o'rniga kalitni yozishingiz mumkin
FRAGMENT_API_KEY = os.getenv("FRAGMENT_API_KEY", "29bd85a7f2a3b7340b73eb048b9149f0947924f2")


# =========================
# FSM HOLATLARI
# =========================
class StarsStates(StatesGroup):
    waiting_for_username = State()
    waiting_for_amount = State()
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


def format_unit_price(unit_price: float) -> str:
    if float(unit_price).is_integer():
        return format_sum(int(unit_price))
    return f"{unit_price:g} so'm"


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


def refund_balance_sync(user_id: int, amount: int) -> None:
    sql.execute(
        """
        UPDATE users
        SET balance = balance + ?,
            total = CASE WHEN total >= ? THEN total - ? ELSE 0 END,
            orders = CASE WHEN orders >= 1 THEN orders - 1 ELSE 0 END
        WHERE id = ?
        """,
        (amount, amount, amount, user_id),
    )
    db.commit()


# =========================
# FRAGMENT API FUNKSIYASI
# =========================
async def buy_stars_via_fragment(username: str, quantity: int) -> tuple[bool, str]:
    clean_username = username.lstrip("@").strip()

    if not FRAGMENT_API_KEY or FRAGMENT_API_KEY == "BU_YERGA_FRAGMENT_API_KALITNI_YOZING":
        return False, "Fragment API kaliti sozlanmagan."

    headers = {
        "Content-Type": "application/json",
        "X-API-Key": FRAGMENT_API_KEY,
    }
    payload = {
        "username": clean_username,
        "amount": quantity,
        "quantity": quantity,
    }

    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as session:
            async with session.post(FRAGMENT_API_URL, json=payload, headers=headers) as resp:
                try:
                    data = await resp.json()
                except Exception:
                    raw_text = await resp.text()
                    data = {"raw": raw_text}

                if resp.status in (200, 201) and data.get("ok") is not False:
                    return True, str(data.get("message") or "Buyurtma bajarildi.")

                err_msg = (
                    data.get("message")
                    or data.get("error")
                    or f"HTTP {resp.status} xatolik"
                )
                return False, str(err_msg)
    except aiohttp.ClientError as e:
        return False, f"Tarmoq xatoligi: {e}"
    except Exception as e:
        return False, f"Kutilmagan xatolik: {e}"


# =========================
# 1-BOSQICH: STARS BO'LIMI
# =========================
@router.message(F.text == "⭐ Stars")
async def stars_start(message: Message, state: FSMContext):
    await state.clear()
    await state.set_state(StarsStates.waiting_for_username)
    await message.answer(
        "⭐ <b>Stars xarid qilish</b>\n\n"
        "Stars yuborilishi kerak bo'lgan foydalanuvchi username'ini kiriting:\n"
        "📍 Misol: <code>@sigma_okela</code>",
        reply_markup=get_username_keyboard(),
        parse_mode="HTML",
    )


# =========================
# 2-BOSQICH: USERNAME QABUL QILISH
# =========================
@router.message(StarsStates.waiting_for_username)
async def stars_receive_username(message: Message, state: FSMContext):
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
    await state.set_state(StarsStates.waiting_for_amount)

    await message.answer(
        f"👤 Qabul qiluvchi: <b>{recipient}</b>\n\n"
        f"🔻 Minimal - {MIN_STARS:,} stars\n"
        f"🔺 Maksimal - {MAX_STARS:,} stars\n\n"
        f"✍🏻 Kerakli miqdorini kiriting:",
        reply_markup=get_back_keyboard(),
        parse_mode="HTML",
    )


# =========================
# 3-BOSQICH: MIQDOR KIRITISH VA TASDIQLASHGA YUBORISH
# =========================
@router.message(StarsStates.waiting_for_amount)
async def stars_receive_amount(message: Message, state: FSMContext):
    text = (message.text or "").strip()

    if text == "🔙 Orqaga":
        await state.set_state(StarsStates.waiting_for_username)
        await message.answer(
            "⭐ <b>Stars xarid qilish</b>\n\n"
            "Stars yuborilishi kerak bo'lgan foydalanuvchi username'ini kiriting:\n"
            "📍 Misol: <code>@sigma_okela</code>",
            reply_markup=get_username_keyboard(),
            parse_mode="HTML",
        )
        return

    raw_text = text.replace(" ", "")

    if not raw_text.isdigit():
        await message.answer(
            "⚠️ Faqat butun son kiriting!\n"
            f"🔻 Minimal - {MIN_STARS:,} stars\n"
            f"🔺 Maksimal - {MAX_STARS:,} stars",
            reply_markup=get_back_keyboard(),
            parse_mode="HTML",
        )
        return

    amount = int(raw_text)
    if amount < MIN_STARS or amount > MAX_STARS:
        await message.answer(
            f"⚠️ Miqdor <b>{MIN_STARS:,}</b> dan <b>{MAX_STARS:,}</b> gacha bo'lishi kerak.\n"
            f"✍🏻 Qayta kiriting:",
            reply_markup=get_back_keyboard(),
            parse_mode="HTML",
        )
        return

    data = await state.get_data()
    recipient = data.get("recipient_username", "@unknown")
    unit_price = get_price_per_star()
    total_price = calc_stars_total(amount)
    user_id = message.from_user.id
    balance = get_balance_sync(user_id)

    if balance < total_price:
        needed = total_price - balance
        await state.set_state(FillBalance.amount)

        await message.answer(
            f"⚠️ <b>Balans yetmayabdi!</b> To'ldirish bo'limiga o'tkazamiz.\n\n"
            f"👤 Qabul qiluvchi: <b>{recipient}</b>\n"
            f"⭐ Miqdor: <b>{amount} ta</b>\n"
            f"💸 Narxi: <b>{format_sum(total_price)}</b>\n"
            f"💰 Balansingiz: <b>{format_sum(balance)}</b>\n"
            f"💳 Yana kerak: <b>{format_sum(needed)}</b>\n\n"
            f"💰 To'ldirmoqchi bo'lgan summani kiriting:",
            reply_markup=get_back_keyboard(),
            parse_mode="HTML",
        )
        return

    await state.update_data(stars_amount=amount, total_price=total_price)
    await state.set_state(StarsStates.waiting_for_confirm)

    await message.answer(
        "🧾 <b>Buyurtmani tasdiqlang</b>\n\n"
        f"👤 Qabul qiluvchi: <b>{recipient}</b>\n"
        f"⭐ Miqdor: <b>{amount:,} ta</b>\n"
        f"💵 Kurs: <b>1 ⭐ = {format_unit_price(unit_price)}</b>\n"
        f"💸 Jami to'lov: <b>{format_sum(total_price)}</b>\n"
        f"💰 Joriy balansingiz: <b>{format_sum(balance)}</b>\n\n"
        "Xaridni tasdiqlaysizmi?",
        reply_markup=get_confirm_keyboard(),
        parse_mode="HTML",
    )


# =========================
# 4-BOSQICH: TASDIQLASH YOKI BEKOR QILISH
# =========================
@router.message(StarsStates.waiting_for_confirm)
async def stars_confirm(message: Message, state: FSMContext, bot: Bot):
    text = (message.text or "").strip()

    if text == "❌ Bekor qilish":
        await state.clear()
        await message.answer(
            "❌ Stars xaridi bekor qilindi.",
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
    amount = int(data.get("stars_amount", 0))
    total_price = int(data.get("total_price", calc_stars_total(amount)))
    user_id = message.from_user.id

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

    status_msg = await message.answer("⏳ <b>Buyurtma Fragment API orqali yuborilmoqda...</b>", parse_mode="HTML")

    ok, api_info = await buy_stars_via_fragment(username=recipient, quantity=amount)
    if not ok:
        refund_balance_sync(user_id, total_price)
        await state.clear()
        await status_msg.edit_text(
            f"❌ <b>Stars yuborishda xatolik yuz berdi!</b>\n"
            f"Sabab: <code>{api_info}</code>\n\n"
            f"💸 Mablag'ingiz (<b>{format_sum(total_price)}</b>) balansingizga qaytarildi.",
            parse_mode="HTML",
        )
        await message.answer(
            "🏠 Bosh menyu",
            reply_markup=get_main_menu_keyboard(),
        )
        return

    await state.clear()
    new_balance = get_balance_sync(user_id)

    await send_otzif(
        bot=bot,
        user_id=user_id,
        username=message.from_user.username if message.from_user else "",
        product_name="",
        count=amount,
        total=total_price,
        product_type="STARS",
    )

    await status_msg.delete()
    await message.answer(
        f"✅ <b>Buyurtma muvaffaqiyatli bajarildi!</b>\n\n"
        f"👤 Qabul qiluvchi: <b>{recipient}</b>\n"
        f"⭐ Miqdor: <b>{amount} ta</b>\n"
        f"💸 Yechildi: <b>{format_sum(total_price)}</b>\n"
        f"💰 Yangi balans: <b>{format_sum(new_balance)}</b>",
        reply_markup=get_main_menu_keyboard(),
        parse_mode="HTML",
    )
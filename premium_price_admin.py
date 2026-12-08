from aiogram import F, Router
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State

import config
from premium_price import get_premium_prices, set_premium_price

router = Router()


class AdminPremiumPriceStates(StatesGroup):
    waiting_for_months = State()
    waiting_for_price = State()


def _get_admin_ids() -> set[int]:
    ids: set[int] = set()
    for attr in ("ADMIN_ID", "ADMINS", "ADMIN_IDS", "ADMIN"):
        val = getattr(config, attr, None)
        if isinstance(val, int) and val > 0:
            ids.add(val)
        elif isinstance(val, (list, tuple, set)):
            for item in val:
                if isinstance(item, int) and item > 0:
                    ids.add(item)
    return ids


def is_admin(user_id: int) -> bool:
    return user_id in _get_admin_ids()


def format_sum(amount: int) -> str:
    return f"{amount:,}".replace(",", " ") + " so'm"


def get_premium_periods_keyboard() -> ReplyKeyboardMarkup:
    prices = get_premium_prices()
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=f"💎 3 oylik ({format_sum(prices[3])})")],
            [KeyboardButton(text=f"💎 6 oylik ({format_sum(prices[6])})")],
            [KeyboardButton(text=f"💎 12 oylik ({format_sum(prices[12])})")],
            [KeyboardButton(text="🔙 Admin menyuga")],
        ],
        resize_keyboard=True,
    )


def get_admin_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="⭐ 50 ta Stars narxini o'zgartirish")],
            [KeyboardButton(text="💎 Premium narxini o'zgartirish")],
            [KeyboardButton(text="🏠 Bosh menyu")],
        ],
        resize_keyboard=True,
    )


@router.message(F.text == "💎 Premium narxini o'zgartirish")
async def admin_premium_price_start(message: Message, state: FSMContext):
    if not message.from_user or not is_admin(message.from_user.id):
        return

    prices = get_premium_prices()
    await state.clear()
    await state.set_state(AdminPremiumPriceStates.waiting_for_months)
    await message.answer(
        "💎 <b>Telegram Premium narxlarini sozlash</b>\n\n"
        f"• <b>3 oylik:</b> {format_sum(prices[3])}\n"
        f"• <b>6 oylik:</b> {format_sum(prices[6])}\n"
        f"• <b>12 oylik:</b> {format_sum(prices[12])}\n\n"
        "Qaysi muddat narxini o'zgartirmoqchisiz?",
        reply_markup=get_premium_periods_keyboard(),
        parse_mode="HTML",
    )


@router.message(AdminPremiumPriceStates.waiting_for_months)
async def admin_premium_choose_months(message: Message, state: FSMContext):
    if not message.from_user or not is_admin(message.from_user.id):
        return

    text = (message.text or "").strip()
    if text == "🔙 Admin menyuga":
        await state.clear()
        await message.answer("⚙️ Admin menyu", reply_markup=get_admin_menu_keyboard())
        return

    months = None
    if text.startswith("💎 3 oylik"):
        months = 3
    elif text.startswith("💎 6 oylik"):
        months = 6
    elif text.startswith("💎 12 oylik"):
        months = 12

    if months is None:
        await message.answer(
            "⚠️ Pastdagi tugmalardan birini tanlang:",
            reply_markup=get_premium_periods_keyboard(),
        )
        return

    await state.update_data(edit_months=months)
    await state.set_state(AdminPremiumPriceStates.waiting_for_price)
    await message.answer(
        f"✍🏻 <b>{months} oylik Premium</b> uchun yangi narxni so'mda kiriting:\n"
        "📍 Misol: <code>65000</code>",
        reply_markup=ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text="🔙 Orqaga")]],
            resize_keyboard=True,
        ),
        parse_mode="HTML",
    )


@router.message(AdminPremiumPriceStates.waiting_for_price)
async def admin_premium_save_price(message: Message, state: FSMContext):
    if not message.from_user or not is_admin(message.from_user.id):
        return

    text = (message.text or "").strip()
    if text == "🔙 Orqaga":
        await state.set_state(AdminPremiumPriceStates.waiting_for_months)
        await message.answer(
            "Qaysi muddat narxini o'zgartirmoqchisiz?",
            reply_markup=get_premium_periods_keyboard(),
        )
        return

    raw = text.replace(" ", "")
    if not raw.isdigit() or int(raw) <= 0:
        await message.answer("⚠️ Faqat musbat butun son kiriting (masalan: <code>65000</code>):", parse_mode="HTML")
        return

    data = await state.get_data()
    months = int(data.get("edit_months", 3))
    new_price = int(raw)

    prices = set_premium_price(months, new_price)
    await state.clear()
    await message.answer(
        f"✅ <b>{months} oylik Premium narxi yangilandi!</b>\n\n"
        f"• <b>3 oylik:</b> {format_sum(prices[3])}\n"
        f"• <b>6 oylik:</b> {format_sum(prices[6])}\n"
        f"• <b>12 oylik:</b> {format_sum(prices[12])}",
        reply_markup=get_admin_menu_keyboard(),
        parse_mode="HTML",
    )
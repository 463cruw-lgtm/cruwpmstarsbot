import os
from aiogram import F, Router
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State

import config
from star_price import get_50_stars_price, set_50_stars_price

router = Router()


class AdminStarPriceStates(StatesGroup):
    waiting_for_50_stars_price = State()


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
                elif isinstance(item, str) and item.isdigit():
                    ids.add(int(item))
        elif isinstance(val, str) and val.isdigit():
            ids.add(int(val))

    env_val = os.getenv("ADMIN_ID", "").strip()
    if env_val.isdigit() and int(env_val) > 0:
        ids.add(int(env_val))

    return ids


def _is_admin(user_id: int | None) -> bool:
    if not user_id:
        return False
    admin_ids = _get_admin_ids()
    # Agar config'da admin ID topilmasa, bloklab qo'ymaslik uchun True qaytarish mumkin,
    # lekin odatda admin_ids bo'sh bo'lmasligi kerak:
    return user_id in admin_ids if admin_ids else True


def _format_sum(amount: int) -> str:
    return f"{amount:,}".replace(",", " ") + " so'm"


@router.message(F.text == "⭐ 50 ta Stars narxini o'zgartirish")
async def admin_50_stars_price_start(message: Message, state: FSMContext):
    if not _is_admin(message.from_user.id if message.from_user else None):
        return

    current_50 = get_50_stars_price()
    await state.set_state(AdminStarPriceStates.waiting_for_50_stars_price)
    await message.answer(
        f"⭐ <b>Hozirgi 50 ta Stars narxi:</b> <b>{_format_sum(current_50)}</b>\n\n"
        f"Yangi <b>50 ta Stars</b> narxini so'mda kiriting (masalan: <code>11000</code>):",
        parse_mode="HTML",
    )


@router.message(AdminStarPriceStates.waiting_for_50_stars_price)
async def admin_50_stars_price_save(message: Message, state: FSMContext):
    if not _is_admin(message.from_user.id if message.from_user else None):
        return

    raw = (message.text or "").replace(" ", "").strip()
    if not raw.isdigit() or int(raw) <= 0:
        await message.answer(
            "⚠️ Iltimos, 0 dan katta butun son kiriting (masalan: <code>11000</code>).",
            parse_mode="HTML",
        )
        return

    new_50_price = int(raw)
    per_star = set_50_stars_price(new_50_price)
    await state.clear()

    await message.answer(
        f"✅ <b>50 ta Stars narxi yangilandi!</b>\n\n"
        f"⭐ 50 ta narxi: <b>{_format_sum(new_50_price)}</b>\n"
        f"🔹 1 ta Star kursi: <b>{per_star:g} so'm</b>",
        parse_mode="HTML",
    )
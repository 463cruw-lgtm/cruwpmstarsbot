# =========================
# OTZIF KANAL
# =========================

from aiogram import Bot

OTZIF_CHANNEL_ID = "@cruw_otzif"
BOT_USERNAME = "@cruwpromokod_bot"


async def send_otzif(
    bot: Bot,
    user_id: int,
    username: str,
    product_name: str,
    count: int,
    total: int,
    product_type: str,
):
    if product_type == "UC":
        product_text = "🎁 Redem"
    elif product_type == "STARS":
        product_text = "⭐ Stars"
    elif product_type == "GIFT":
        product_text = "🎁 Gift"
    else:
        product_text = "🎁 Promokod"

    if username:
        clean_username = username.lstrip("@")
        user_text = f"@{clean_username}"
    else:
        user_text = "Username yo'q"

    text = (
        f"🛒 <b>Yangi xarid</b> (OTZIF)\n\n"
        f"👤 Foydalanuvchi: ID: <code>{user_id}</code>\n"
        f"👤 User: {user_text}\n"
        f"💰 Narx: <b>{total:,} so'm</b>\n"
        f"🤖 Bot: {BOT_USERNAME}\n"
        f"{product_text}: {product_name} SONI {count} TA"
    )

    try:
        await bot.send_message(
            chat_id=OTZIF_CHANNEL_ID,
            text=text,
            parse_mode="HTML",
        )
        print("✅ OTZIF kanalga xarid yuborildi")
    except Exception as e:
        print("❌ OTZIF kanalga yuborishda xato:", e)
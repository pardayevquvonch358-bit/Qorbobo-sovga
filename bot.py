import os, asyncio
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo
from aiogram.utils.keyboard import InlineKeyboardBuilder

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
TOKEN=os.getenv("BOT_TOKEN","")
APP_URL=os.getenv("PUBLIC_APP_URL","").rstrip("/")
CHANNEL="@Quvonch_mumin616"
CHANNEL_URL="https://t.me/Quvonch_mumin616"

async def is_subscribed(bot: Bot, user_id: int) -> bool:
    try:
        member=await bot.get_chat_member(CHANNEL,user_id)
        return member.status in ("creator","administrator","member") or (
            member.status=="restricted" and getattr(member,"is_member",False)
        )
    except Exception:
        return False

def gate_keyboard():
    b=InlineKeyboardBuilder()
    b.row(InlineKeyboardButton(text="📢 Kanalga obuna bo‘lish",url=CHANNEL_URL))
    b.row(InlineKeyboardButton(text="✅ Obunani tekshirish",callback_data="check_sub"))
    return b.as_markup()

def app_keyboard():
    b=InlineKeyboardBuilder()
    if APP_URL.startswith("https://"):
        b.row(InlineKeyboardButton(text="🎄 Qorbobo sovg‘asini ochish",web_app=WebAppInfo(url=APP_URL)))
    else:
        b.row(InlineKeyboardButton(text="⚙️ Mini App hali sozlanmagan",callback_data="not_ready"))
    return b.as_markup()

async def main():
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN .env faylida kiritilmagan.")
    bot=Bot(TOKEN)
    dp=Dispatcher()

    @dp.message(CommandStart())
    async def start(message: Message):
        if await is_subscribed(bot,message.from_user.id):
            await message.answer("🎅 Xush kelibsiz! Qorbobo sovg‘asi sizni kutmoqda.",reply_markup=app_keyboard())
        else:
            await message.answer(
                "🎄 Qorbobo sovg‘asiga kirish uchun avval kanalimizga obuna bo‘ling.\n\n"
                "Obuna bo‘lgach, «Obunani tekshirish» tugmasini bosing.",
                reply_markup=gate_keyboard()
            )

    @dp.callback_query(F.data=="check_sub")
    async def check(callback: CallbackQuery):
        if await is_subscribed(bot,callback.from_user.id):
            await callback.message.edit_text(
                "🎉 Obuna tasdiqlandi!\nQorbobo sovg‘asiga xush kelibsiz.",
                reply_markup=app_keyboard()
            )
            await callback.answer("Obuna tasdiqlandi!")
        else:
            await callback.answer("Avval kanalga obuna bo‘ling.",show_alert=True)

    @dp.callback_query(F.data=="not_ready")
    async def not_ready(callback: CallbackQuery):
        await callback.answer("Mini App URL manzili .env faylida sozlanmagan.",show_alert=True)

    await dp.start_polling(bot)

if __name__=="__main__":
    asyncio.run(main())

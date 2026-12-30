import asyncio
import os
from aiohttp import web
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo, LabeledPrice

BOT_TOKEN = os.getenv("BOT_TOKEN")
WEBAPP_URL = os.getenv("WEBAPP_URL")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

@dp.message(CommandStart())
async def start(message: types.Message):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🚀 Играть в Star Tycoon", web_app=WebAppInfo(url=WEBAPP_URL))]
    ])
    await message.answer(
        "Добро пожаловать в **Star Tycoon**!\n\n"
        "Тапай по звезде, прокачивай силу клика и строй космическую империю.",
        reply_markup=kb,
        parse_mode="Markdown"
    )

@dp.pre_checkout_query()
async def pre_checkout(query: types.PreCheckoutQuery):
    await query.answer(ok=True)

@dp.message(F.successful_payment)
async def success_payment(message: types.Message):
    await message.answer("⚡ Звезда полностью заряжена! Возвращайся в игру.")

async def index(request):
    return web.FileResponse("index.html")

async def create_invoice(request):
    try:
        link = await bot.create_invoice_link(
            title="Восстановление звезды",
            description="Мгновенно заряжает звезду на 100%",
            payload="restore_star",
            currency="XTR",
            prices=[LabeledPrice(label="Заряд 100%", amount=5)]
        )
        return web.json_response({"invoice_link": link})
    except Exception as e:
        return web.json_response({"error": str(e)}, status=500)

async def main():
    app = web.Application()
    app.router.add_get("/", index)
    app.router.add_post("/invoice", create_invoice)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.getenv("PORT", 8080))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())

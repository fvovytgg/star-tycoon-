import asyncio, os, sqlite3, json, aiohttp
from aiohttp import web
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo, LabeledPrice
CRYPTO_TOKEN = os.getenv("CRYPTO_PAY_TOKEN")
bot = Bot(token=os.getenv("BOT_TOKEN"))
dp = Dispatcher()
db = sqlite3.connect("refs.db")
db.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, ref INTEGER, name TEXT, score INTEGER DEFAULT 0)")
db.commit()

@dp.message(CommandStart())
async def start(m: types.Message):
    uid = m.from_user.id
    name = (m.from_user.first_name or "Магнат")[:20]
    args = m.text.split()
    ref = int(args[1]) if len(args) > 1 and args[1].isdigit() and int(args[1]) != uid else None
    if not db.execute("SELECT 1 FROM users WHERE id=?", (uid,)).fetchone():
        db.execute("INSERT INTO users (id, ref, name, score) VALUES (?,?,?,0)", (uid, ref, name))
        db.commit()
    cnt = db.execute("SELECT COUNT(*) FROM users WHERE ref=?", (uid,)).fetchone()[0]
    url = f"{os.getenv('WEBAPP_URL')}?refs={cnt}"
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🚀 Играть в Star Tycoon", web_app=WebAppInfo(url=url))]])
    await m.answer(f"Добро пожаловать в **Star Tycoon**!\n👥 Друзей: **{cnt}** (+{cnt*5}% к доходу)", reply_markup=kb, parse_mode="Markdown")

@dp.pre_checkout_query()
async def pre(q: types.PreCheckoutQuery):
    await q.answer(ok=True)

@dp.message(F.successful_payment)
async def paid(m: types.Message):
    await m.answer("⚡ Покупка успешно зачислена!")

async def index(r):
    return web.FileResponse("index.html")

async def invoice(r):
    t = r.query.get("type", "refill")
    cfg = {
        "refill": ("Заряд звезды 100%", "Мгновенно восполняет яркость звезды", 5),
        "vip": ("VIP +20% навсегда", "Постоянный бонус +20% ко всему доходу", 20),
        "offline": ("x2 Офлайн-доход", "Удваивает накопленные за время отсутствия очки", 3),
        "chest": ("Квантовый сундук (20 мин)", "Мгновенно даёт 20 минут текущего пассивного дохода", 10),
        "turbo": ("Турбо x2 (15 мин)", "Удваивает весь доход на 15 минут", 10),
        "inf": ("Вечный реактор (30 мин)", "Звезда не тратит энергию 30 минут", 15),
        "drone": ("Авто-дрон навсегда", "Делает 2 авто-клика в сек без траты энергии", 30)
    }
    title, desc, price = cfg.get(t, cfg["refill"])
    try:
        link = await bot.create_invoice_link(title=title, description=desc, payload=t, currency="XTR", prices=[LabeledPrice(label=title, amount=price)])
        return web.json_response({"invoice_link": link})
    except Exception as e:
        return web.json_response({"error": str(e)}, status=500)

async def sync_score(r):
    try:
        data = await r.json()
        uid = int(data.get("id", 0))
        name = str(data.get("name", "Магнат"))[:20]
        score = int(data.get("score", 0))
        if uid:
            db.execute("INSERT INTO users (id, name, score) VALUES (?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name, score=MAX(users.score, excluded.score)", (uid, name, score))
            db.commit()
        total = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        rows = db.execute("SELECT name, score FROM users WHERE score > 0 ORDER BY score DESC LIMIT 10").fetchall()
        return web.json_response({"total": total, "top": [{"name": x[0] or "Магнат", "score": x[1]} for x in rows]})
    except Exception:
        return web.json_response({"total": 1, "top": []})
CRYPTO_API = (
    "https://pay."
    "crypt.bot/api"
   )
CRYPTO_HEADERS = {"Crypto-Pay-API-Token": CRYPTO_TOKEN, "Content-Type": "application/json"}
CRYPTO_PRICES = {
    "refill": ("Заряд звезды 100%", "0.15"),
    "offline": ("x2 Офлайн-доход", "0.10"),
    "turbo": ("Турбо x2 (15 мин)", "0.25"),
    "chest": ("Квантовый сундук (20 мин)", "0.25"),
    "inf": ("Вечный реактор (30 мин)", "0.35"),
    "vip": ("VIP +20% навсегда", "0.50"),
    "drone": ("Авто-дрон навсегда", "0.75")
}

async def crypto_invoice(r):
    t = r.query.get("type", "refill")
    asset = r.query.get("asset", "")
    title, amount = CRYPTO_PRICES.get(t, CRYPTO_PRICES["refill"])
    payload = {
        "currency_type": "fiat",
        "fiat": "USD",
        "amount": amount,
        "accepted_assets": asset if asset in ["USDT", "TON", "SOL", "TRX", "BTC", "ETH", "LTC", "BNB", "USDC"] else "USDT,TON,TRX,SOL,BTC",
        "description": title,
        "payload": t,
        "expires_in": 900
    }
    try:
        async with aiohttp.ClientSession() as s:
            async with s.post(f"{CRYPTO_API}/createInvoice", json=payload, headers=CRYPTO_HEADERS) as resp:
                data = await resp.json()
                if data.get("ok"):
                    res = data["result"]
                    return web.json_response({"invoice_id": res["invoice_id"], "pay_url": res["mini_app_invoice_url"]})
                return web.json_response({"error": str(data.get("error"))}, status=500)
    except Exception as e:
        return web.json_response({"error": str(e)}, status=500)

async def crypto_check(r):
    inv_id = r.query.get("id", "")
    try:
        async with aiohttp.ClientSession() as s:
            async with s.get(f"{CRYPTO_API}/getInvoices?invoice_ids={inv_id}", headers=CRYPTO_HEADERS) as resp:
                data = await resp.json()
                items = data.get("result", {}).get("items", [])
                return web.json_response({"status": items[0]["status"] if items else "not_found"})
    except Exception as e:
        return web.json_response({"error": str(e)}, status=500)

async def main():
    app = web.Application()
    app.router.add_get("/", index)
    app.router.add_post("/invoice", invoice)
    app.router.add_post("/crypto-invoice", crypto_invoice)
    app.router.add_get("/crypto-check", crypto_check)
    app.router.add_post("/api/top", sync_score)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", int(os.getenv("PORT", 8080))).start()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())

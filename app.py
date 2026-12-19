import asyncio, os, re, tempfile, random
from contextlib import asynccontextmanager
from pathlib import Path
from statistics import median

import pytesseract
from PIL import Image, ImageEnhance, ImageOps
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from database import init_db, add_rounds, get_rounds, get_stats, get_total_count

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
pytesseract.pytesseract.tesseract_cmd = os.getenv("TESSERACT_CMD", r"C:\Program Files\Tesseract-OCR\tesseract.exe")
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
raw_ids = os.getenv("TELEGRAM_ALLOWED_USER_IDS", "").strip()
ALLOWED_IDS = {int(x.strip()) for x in raw_ids.split(",") if x.strip().isdigit()}
PORT = int(os.getenv("PORT", "8000"))
ANALYSIS_WINDOW = max(30, min(int(os.getenv("ANALYSIS_WINDOW", "100")), 5000))
EXTENSION_API_KEY = os.getenv("EXTENSION_API_KEY", "").strip()

class SnapshotPayload(BaseModel):
    values: list[str] = Field(min_length=1, max_length=300)
    captured_at: str | None = None
pending = {}
bot = Bot(BOT_TOKEN) if BOT_TOKEN else None
dp = Dispatcher()

def is_allowed(user_id):
    return not ALLOWED_IDS or user_id in ALLOWED_IDS

def extract_multipliers(image_path):
    image = Image.open(image_path).convert("RGB")
    best, pattern = [], r"(?<!\d)(\d{1,5}(?:[.,]\d{1,2})?)\s*[xX×]"
    for angle in (0, 90, 180, 270):
        im = image.rotate(angle, expand=True)
        scale = min(3, max(1, 1800 / max(im.size)))
        if scale > 1:
            im = im.resize((int(im.width * scale), int(im.height * scale)))
        im = ImageEnhance.Contrast(ImageOps.autocontrast(ImageOps.grayscale(im))).enhance(1.8)
        text = pytesseract.image_to_string(im, config="--psm 11")
        vals = []
        for m in re.finditer(pattern, text):
            try:
                v = float(m.group(1).replace(",", "."))
                if 1 <= v <= 100000: vals.append(round(v, 2))
            except ValueError:
                pass
        if len(vals) > len(best): best = vals
    return best

def build_scenarios():
    rows = get_rounds(ANALYSIS_WINDOW)
    values = [float(r["multiplier"]) for r in rows if r.get("multiplier") is not None]
    if not values:
        return {"available": False, "sample_size": 0, "window": ANALYSIS_WINDOW, "scenarios": []}
    # Historical bootstrap samples for a testing demonstration, not forecasts.
    rng = random.SystemRandom()
    return {
        "available": True, "sample_size": len(values), "window": ANALYSIS_WINDOW,
        "historical_median": round(median(values), 2),
        "historical_average": round(sum(values) / len(values), 2),
        "scenarios": [round(rng.choice(values), 2) for _ in range(10)],
        "method": "Empirical bootstrap from saved historical multipliers",
        "message": "Illustrative historical samples only; not predictions."
    }

def format_scenarios():
    r = build_scenarios()
    if not r["available"]:
        return "✈️ <b>AVIATOR INTELLIGENCE</b>\n\nNo confirmed rounds yet. Send a screenshot first."
    lines = ["✈️ <b>AVIATOR INTELLIGENCE</b>", "", "📊 <b>HISTORICAL ANALYSIS</b>",
             f"Rounds analysed: <b>{r['sample_size']}</b>",
             f"Historical median: <b>{r['historical_median']:.2f}x</b>",
             f"Historical average: <b>{r['historical_average']:.2f}x</b>", "",
             "🧪 <b>10 SIMULATED SCENARIOS</b>"]
    lines += [f"Round {i:02d} → <b>{v:.2f}x</b>" for i, v in enumerate(r["scenarios"], 1)]
    lines += ["", "⚠️ <i>These are samples from past data, not forecasts of the next 10 rounds. "
              "Past results cannot reliably determine future crash points.</i>"]
    return "\n".join(lines)

def format_stats(s):
    if not s["count"]: return "No rounds saved yet. Send an Aviator screenshot to begin."
    return ("📊 <b>Historical statistics</b>\n"
            f"Rounds: <b>{s['count']}</b>\nAverage: <b>{s['average']:.2f}x</b>\n"
            f"Median: <b>{s['median']:.2f}x</b>\nHighest: <b>{s['highest']:.2f}x</b>\n"
            f"Below 2x: <b>{s['below_2_pct']:.1f}%</b>\n2x–4.99x: <b>{s['two_to_five_pct']:.1f}%</b>\n"
            f"5x–9.99x: <b>{s['five_to_ten_pct']:.1f}%\n10x+: {s['ten_plus_pct']:.1f}%</b>")

@dp.message(CommandStart())
async def start(message: Message):
    if not is_allowed(message.from_user.id):
        await message.answer("This bot is private."); return
    await message.answer("✈️ <b>Aviator Intelligence – Testing Bot</b>\n\n"
        "Send an Aviator screenshot as a photo. Check OCR values and press Save.\n\n"
        "/stats – historical stats\n/history – latest rounds\n/scenarios – 10 simulated historical scenarios\n/help – instructions\n\n"
        "⚠️ This is a statistical testing tool, not a crash-point predictor.", parse_mode="HTML")

@dp.message(Command("help"))
async def help_cmd(message: Message):
    if is_allowed(message.from_user.id):
        await message.answer("Send a clear screenshot, check detected multipliers, then Save or Cancel. "
                             "Use /scenarios for 10 illustrative historical samples. OCR can misread values.")

@dp.message(Command("stats"))
async def stats_cmd(message: Message):
    if is_allowed(message.from_user.id):
        await message.answer(format_stats(get_stats()), parse_mode="HTML")

@dp.message(Command("scenarios"))
@dp.message(Command("estimate"))
async def scenarios_cmd(message: Message):
    if is_allowed(message.from_user.id):
        await message.answer(format_scenarios(), parse_mode="HTML")

@dp.message(Command("history"))
async def history_cmd(message: Message):
    if not is_allowed(message.from_user.id): return
    rows = get_rounds(20)
    if not rows:
        await message.answer("No rounds saved yet."); return
    lines = ["🧾 <b>Latest saved rounds</b>"]
    lines += [f"{i}. <b>{float(r['multiplier']):.2f}x</b> · {r['source']} · {r['created_at']}"
              for i, r in enumerate(rows, 1)]
    await message.answer("\n".join(lines), parse_mode="HTML")

@dp.message(F.photo)
async def photo_handler(message: Message):
    if not is_allowed(message.from_user.id):
        await message.answer("This bot is private."); return
    if not bot:
        await message.answer("BOT_TOKEN is missing. Add it to .env."); return
    status = await message.answer("🔎 Reading screenshot...")
    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp: path = tmp.name
    try:
        await bot.download(message.photo[-1], destination=path)
        values = await asyncio.to_thread(extract_multipliers, path)
    except Exception as exc:
        await status.edit_text(f"OCR failed: {type(exc).__name__}. Check Tesseract and try again."); return
    finally:
        try: os.unlink(path)
        except OSError: pass
    if not values:
        await status.edit_text("No multiplier detected. Try a clearer or cropped screenshot."); return
    pending[message.from_user.id] = values
    preview = "\n".join(f"• {v:.2f}x" for v in values[:40])
    if len(values) > 40: preview += f"\n... and {len(values)-40} more"
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Save detected values", callback_data="save_ocr"),
        InlineKeyboardButton(text="Cancel", callback_data="cancel_ocr")]])
    await status.edit_text(f"Found <b>{len(values)}</b> candidate(s):\n\n{preview}\n\n"
                           "Check every value before saving.", parse_mode="HTML", reply_markup=keyboard)

@dp.callback_query(F.data.in_({"save_ocr", "cancel_ocr"}))
async def confirm_ocr(callback: CallbackQuery):
    uid = callback.from_user.id
    if not is_allowed(uid):
        await callback.answer("Not authorized.", show_alert=True); return
    values = pending.pop(uid, None)
    if callback.data == "cancel_ocr":
        await callback.message.edit_text("Cancelled. Nothing was saved.")
    elif not values:
        await callback.message.edit_text("No pending OCR results. Send the screenshot again.")
    else:
        count = add_rounds(values, source="Telegram screenshot OCR")
        await callback.message.edit_text(f"✅ Saved {count} multiplier(s).\n\n" + format_scenarios(), parse_mode="HTML")
    await callback.answer()

@asynccontextmanager
async def lifespan(application):
    init_db()
    task = asyncio.create_task(dp.start_polling(bot, handle_signals=False)) if bot else None
    yield
    if task:
        task.cancel()
        try: await task
        except asyncio.CancelledError: pass
    if bot: await bot.session.close()

app = FastAPI(title="Aviator Intelligence Testing Dashboard", lifespan=lifespan)

@app.get("/", response_class=HTMLResponse)
async def dashboard():
    return (BASE_DIR / "static" / "index.html").read_text(encoding="utf-8")

@app.get("/api/stats")
async def api_stats(): return get_stats()

@app.get("/api/rounds")
async def api_rounds(limit: int = 100): return {"rounds": get_rounds(max(1, min(limit, 500)))}

@app.get("/api/scenarios")
@app.get("/api/estimate")
async def api_scenarios(): return build_scenarios()



@app.post("/api/extension/snapshot")
async def extension_snapshot(payload: SnapshotPayload, x_extension_key: str = Header(default="")):
    if not EXTENSION_API_KEY or x_extension_key != EXTENSION_API_KEY:
        raise HTTPException(status_code=401, detail="Unauthorized")
    # The extension sends the currently visible history snapshot. Since the
    # page does not expose a verified round ID, this endpoint intentionally
    # stores a snapshot as a review batch rather than pretending each item is
    # a uniquely identified new round.
    vals = []
    for raw in payload.values:
        text_value = str(raw).strip().lower().replace("×", "x")
        m = re.fullmatch(r"(\d{1,5}(?:\.\d{1,2})?)x", text_value)
        if m:
            v = float(m.group(1))
            if 1 <= v <= 100000:
                vals.append(round(v, 2))
    if not vals:
        raise HTTPException(status_code=400, detail="No valid multipliers")
    # Save as candidates with explicit source. Existing add_rounds semantics
    # do not provide reliable duplicate protection without round IDs.
    count = add_rounds(vals, source="Browser extension snapshot (review needed)")
    return {"accepted": count, "saved_as": "snapshot candidates",
            "warning": "No verified round IDs; duplicate rounds may exist. Review before treating as unique history."}

@app.get("/health")
async def health(): return {"status": "ok", "telegram_configured": bool(BOT_TOKEN), "total_rounds": get_total_count()}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=PORT)

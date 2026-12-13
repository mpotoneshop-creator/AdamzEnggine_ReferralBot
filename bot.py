import os
import sqlite3
import logging
import asyncio
import json
import urllib.request
import urllib.error
from datetime import datetime, timezone

from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
    BotCommand, MenuButtonCommands,
)
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, ContextTypes,
)

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHANNEL = os.environ["REQUIRED_CHANNEL"]
BOT_USERNAME = os.environ["BOT_USERNAME"].lstrip("@")
ADMIN_IDS = {
    int(value.strip())
    for value in os.getenv("ADMIN_IDS", "").split(",")
    if value.strip().isdigit()
}
DB_PATH = os.getenv("DB_PATH", "referrals.sqlite3")
REWARD_EVERY = 2
CF_API_URL = os.getenv("PANEL_URL", "").rstrip("/")
CF_BOT_SECRET = os.getenv("BOT_API_SECRET", "")


def cloudflare_generate_key(telegram_id):
    if not CF_API_URL or not CF_BOT_SECRET:
        raise RuntimeError("Konfigurasi Cloudflare belum lengkap.")

    url = CF_API_URL + "/api/bot/claim"

    payload = json.dumps({
        "telegram_id": str(telegram_id)
    }).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "X-Bot-Secret": CF_BOT_SECRET,
            "User-Agent": "AdamzReferralBot/1.0"
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            result = json.loads(response.read().decode("utf-8"))

    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"Cloudflare HTTP {exc.code}: {detail[:300]}"
        )

    if not result.get("ok") or not result.get("key"):
        raise RuntimeError("Cloudflare gagal menerbitkan key.")

    return result


logging.basicConfig(
    level=logging.WARNING,
    format="%(levelname)s:%(name)s:%(message)s",
)
log = logging.getLogger("adamz-referral")


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            referred_by INTEGER,
            joined_at TEXT NOT NULL,
            valid INTEGER NOT NULL DEFAULT 0,
            total_claimed INTEGER NOT NULL DEFAULT 0
        )
    """)
    conn.commit()
    return conn


async def is_member(context, user_id):
    try:
        member = await context.bot.get_chat_member(CHANNEL, user_id)
        return member.status in ("member", "administrator", "creator")
    except Exception as exc:
        log.warning("Pemeriksaan channel gagal: %s", exc)
        return False


async def require_access(update, context):
    user_id = update.effective_user.id
    if user_id in ADMIN_IDS:
        return True
    if await is_member(context, user_id):
        return True

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton(
            "📢 GABUNG CHANNEL",
            url=f"https://t.me/{CHANNEL.lstrip('@')}"
        )],
        [InlineKeyboardButton("🔄 CEK KEANGGOTAAN", callback_data="check_join")],
    ])
    await update.effective_message.reply_text(
        "Untuk menggunakan bot, silakan bergabung ke channel Telegram terlebih dahulu.",
        reply_markup=keyboard,
    )
    return False


def referral_stats(user_id):
    conn = db()
    row = conn.execute(
        "SELECT COUNT(*) FROM users WHERE referred_by=? AND valid=1",
        (user_id,),
    ).fetchone()
    claimed_row = conn.execute(
        "SELECT total_claimed FROM users WHERE user_id=?",
        (user_id,),
    ).fetchone()
    conn.close()
    invited = row[0] if row else 0
    claimed = claimed_row[0] if claimed_row else 0
    return invited, claimed, max(0, invited // REWARD_EVERY - claimed)


async def process_claim(user_id, message):
    conn = db()

    try:
        row = conn.execute(
            "SELECT total_claimed FROM users WHERE user_id=?",
            (user_id,)
        ).fetchone()

        if not row:
            await message.reply_text("Silakan ketik /start terlebih dahulu.")
            return

        if user_id not in ADMIN_IDS:
            invited, _, available = referral_stats(user_id)

            if available < 1:
                await message.reply_text(
                    f"Referral valid: {invited}/2.\n"
                    "Kamu membutuhkan 2 undangan untuk mendapatkan key."
                )
                return

        await message.reply_text("⏳ Sedang membuat license key...")

        result = await asyncio.to_thread(
            cloudflare_generate_key, user_id
        )

        if user_id not in ADMIN_IDS:
            conn.execute(
                "UPDATE users SET total_claimed=total_claimed+1 "
                "WHERE user_id=?",
                (user_id,)
            )
            conn.commit()

        await message.reply_text(
            "🎉 LICENSE KEY BERHASIL DIBUAT!\n\n"
            f"🔑 Key: `{result['key']}`\n"
            "⏳ Durasi: 1 Hari\n"
            "📱 Device: 1",
            parse_mode="Markdown"
        )

    except Exception as exc:
        log.exception("Proses klaim gagal")
        await message.reply_text(
            f"❌ Gagal membuat key.\nDetail: {str(exc)[:300]}"
        )

    finally:
        conn.close()


async def show_menu(message, user):
    invited, _, available = referral_stats(user.id)
    link = f"https://t.me/{BOT_USERNAME}?start={user.id}"
    admin_text = (
        "\n\n🛠 MODE ADMIN/TESTER AKTIF\n"
        "Akun ini bebas akses dan tidak dihitung sebagai referral."
        if user.id in ADMIN_IDS else ""
    )
    text = (
        "╔══════════════════════════╗\n"
        "      ADAMZENGGINE REFERRAL\n"
        "╚══════════════════════════╝\n\n"
        f"👥 Undangan valid: {invited}\n"
        f"🎟 Reward tersedia: {available}\n"
        "🎁 Hadiah: 1 key setiap 2 undangan\n"
        "⏳ Masa aktif hadiah: 1 hari\n\n"
        f"🔗 LINK REFERRAL KAMU:\n{link}"
        f"{admin_text}"
    )
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("🔗 LINK REFERRAL SAYA", callback_data="my_link")],
        [InlineKeyboardButton("📊 CEK REFERRAL", callback_data="status")],
        [InlineKeyboardButton("🎁 CLAIM KEY 1 HARI", callback_data="claim")],
    ])
    await message.reply_text(text, reply_markup=keyboard)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not await require_access(update, context):
        return

    referrer = None
    if context.args:
        try:
            candidate = int(context.args[0])
            if candidate != user_id and user_id not in ADMIN_IDS:
                referrer = candidate
        except ValueError:
            pass

    conn = db()
    existing = conn.execute(
        "SELECT user_id FROM users WHERE user_id=?", (user_id,)
    ).fetchone()

    if not existing:
        valid = 0 if user_id in ADMIN_IDS else 1
        conn.execute(
            "INSERT INTO users(user_id,referred_by,joined_at,valid) VALUES(?,?,?,?)",
            (user_id, referrer, datetime.now(timezone.utc).isoformat(), valid),
        )
    conn.commit()
    conn.close()
    await show_menu(update.effective_message, update.effective_user)


async def myid_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        f"Telegram ID kamu: {update.effective_user.id}\n"
        "Masukkan angka ini ke ADMIN_IDS pada .env untuk akses tester."
    )


async def status_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await require_access(update, context):
        return
    invited, _, available = referral_stats(update.effective_user.id)
    await update.effective_message.reply_text(
        f"📊 STATUS REFERRAL\n"
        f"👥 Undangan valid: {invited}\n"
        f"🎁 Reward tersedia: {available}\n"
        "Syarat: 2 undangan valid = 1 reward."
    )


async def claim_cmd(update, context):
    if not await require_access(update, context):
        return

    await process_claim(
        update.effective_user.id,
        update.effective_message
    )


async def button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id

    if query.data == "check_join":
        if user_id in ADMIN_IDS or await is_member(context, user_id):
            await query.edit_message_text("Akses terverifikasi. Ketik /start untuk membuka menu.")
        else:
            await query.answer("Belum terdeteksi bergabung. Pastikan bot admin channel.", show_alert=True)
        return

    if not await require_callback_access(query, context):
        return

    if query.data == "my_link":
        await query.message.reply_text(
            f"Link referral kamu:\nhttps://t.me/{BOT_USERNAME}?start={user_id}"
        )
    elif query.data == "status":
        invited, _, available = referral_stats(user_id)
        await query.message.reply_text(
            f"👥 Undangan valid: {invited}\n🎁 Reward tersedia: {available}"
        )
    elif query.data == "claim":
        await process_claim(user_id, query.message)


async def require_callback_access(query, context):
    user_id = query.from_user.id
    if user_id in ADMIN_IDS or await is_member(context, user_id):
        return True
    await query.message.reply_text("Silakan join channel terlebih dahulu.")
    return False


async def post_init(app):
    await app.bot.set_my_commands([
        BotCommand("start", "Buka menu utama"),
        BotCommand("referral", "Lihat link referral"),
        BotCommand("status", "Cek jumlah undangan"),
        BotCommand("claim", "Klaim hadiah key 1 hari"),
        BotCommand("myid", "Lihat Telegram ID untuk akses tester"),
    ])
    await app.bot.set_chat_menu_button(menu_button=MenuButtonCommands())
    try:
        chat = await app.bot.get_chat(CHANNEL)
        log.warning("Channel terdeteksi: %s", getattr(chat, "title", CHANNEL))
    except Exception as exc:
        log.error("Channel tidak valid atau bot tidak punya akses: %s", exc)


async def referral_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await start(update, context)


def main():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .post_init(post_init)
        .build()
    )
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("referral", referral_cmd))
    app.add_handler(CommandHandler("status", status_cmd))
    app.add_handler(CommandHandler("claim", claim_cmd))
    app.add_handler(CommandHandler("myid", myid_cmd))
    app.add_handler(CallbackQueryHandler(button))
    app.run_polling()


if __name__ == "__main__":
    main()


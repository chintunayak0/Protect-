import os
import time
import threading
from flask import Flask
from telegram import Update, ChatPermissions
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

# ===== ENV =====
BOT_TOKEN = os.getenv("BOT_TOKEN")

# ===== FLASK SERVER =====
app = Flask(__name__)

@app.route("/")
def home():
    return "Bot is alive!"

def run_flask():
    app.run(host="0.0.0.0", port=10000)

# ===== SETTINGS =====
ANTI_LINK = True
SPAM_LIMIT = 5
SPAM_TIME = 5
WARN_LIMIT = 3

user_messages = {}
user_warns = {}
protection_enabled = True


# ===== ADMIN CHECK =====
async def is_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id
    member = await context.bot.get_chat_member(chat_id, user_id)
    return member.status in ["administrator", "creator"]


# ===== COMMANDS =====
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("🔒 Protection Bot Active!")

async def protect_on(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update, context):
        await update.message.reply_text("❌ Admin only command")
        return

    global protection_enabled
    protection_enabled = True
    await update.message.reply_text("✅ Protection Enabled")

async def protect_off(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update, context):
        await update.message.reply_text("❌ Admin only command")
        return

    global protection_enabled
    protection_enabled = False
    await update.message.reply_text("❌ Protection Disabled")


# ===== WARN SYSTEM =====
async def warn_user(update: Update, user_id):
    user_warns[user_id] = user_warns.get(user_id, 0) + 1

    if user_warns[user_id] >= WARN_LIMIT:
        await update.effective_chat.ban_member(user_id)
        await update.message.reply_text("🚫 User banned (Too many warns)")
    else:
        await update.message.reply_text(
            f"⚠️ Warning {user_warns[user_id]}/{WARN_LIMIT}"
        )


# ===== MESSAGE CHECK =====
async def check_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global user_messages

    if not protection_enabled:
        return

    message = update.message
    user_id = message.from_user.id
    text = message.text or ""

    # 👮 Ignore admins
    member = await context.bot.get_chat_member(update.effective_chat.id, user_id)
    if member.status in ["administrator", "creator"]:
        return

    # 🚫 ANTI LINK
    if ANTI_LINK and ("http://" in text or "https://" in text or "t.me" in text):
        await message.delete()
        await warn_user(update, user_id)
        return

    # ⚠️ ANTI @ SPAM
    if "@" in text:
        if text.count("@") >= 3:
            await message.delete()
            await warn_user(update, user_id)
            return

    # 🧠 ANTI SPAM
    now = time.time()

    if user_id not in user_messages:
        user_messages[user_id] = []

    user_messages[user_id].append(now)
    user_messages[user_id] = [t for t in user_messages[user_id] if now - t < SPAM_TIME]

    if len(user_messages[user_id]) > SPAM_LIMIT:
        try:
            await update.effective_chat.restrict_member(
                user_id,
                permissions=ChatPermissions(can_send_messages=False),
                until_date=now + 60,
            )
            await message.reply_text("🚫 Muted for spam (1 min)")
        except:
            pass


# ===== WELCOME =====
async def welcome(update: Update, context: ContextTypes.DEFAULT_TYPE):
    for user in update.message.new_chat_members:
        await update.message.reply_text(f"👋 Welcome {user.first_name}!")


# ===== BOT LOOP (AUTO RESTART) =====
def run_bot():
    while True:
        try:
            print("Bot starting...")
            app_bot = ApplicationBuilder().token(BOT_TOKEN).build()

            app_bot.add_handler(CommandHandler("start", start))
            app_bot.add_handler(CommandHandler("protect_on", protect_on))
            app_bot.add_handler(CommandHandler("protect_off", protect_off))

            app_bot.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, check_message))
            app_bot.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, welcome))

            app_bot.run_polling()

        except Exception as e:
            print(f"Error: {e}")
            print("Restarting in 5 sec...")
            time.sleep(5)


# ===== MAIN =====
if __name__ == "__main__":
    threading.Thread(target=run_flask).start()
    run_bot()
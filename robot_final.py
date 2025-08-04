# ======================================================================
# بخش 1: وارد کردن کتابخانه‌ها (Imports)
# ======================================================================
import asyncio
import google.generativeai as genai
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler, filters,
    ContextTypes, CallbackQueryHandler, ConversationHandler
)
import requests
import nest_asyncio
import sqlite3
import os

nest_asyncio.apply()

# ======================================================================
# بخش 2: تنظیمات اصلی (Configuration)
# ======================================================================
TELEGRAM_TOKEN = "6847157910:AAFD-m0KxXuhFAzlAA71V4brMO09_p1WvT4"
GOOGLE_API_KEY = "AIzaSyD2ddc2HRWBT9Vvk7VKGnhSza0hE7l4j6Q"
ADMIN_USER_ID = 427506502 # آیدی عددی تلگرام خودتان را اینجا وارد کنید
DB_FILE = "users.db"

# تعریف مرحله‌ها (States) برای مکالمه
GETTING_FEEDBACK, GETTING_RATING = range(2)

# ======================================================================
# بخش 3: تنظیمات اولیه (Setup)
# ======================================================================
def setup_database():
    """دیتابیس و جدول کاربران را می‌سازد"""
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, first_name TEXT NOT NULL, username TEXT)')
    conn.commit()
    conn.close()
    print("دیتابیس با موفقیت تنظیم شد.")

try:
    genai.configure(api_key=GOOGLE_API_KEY)
    model = genai.GenerativeModel('gemini-1.5-flash')
    print("مدل هوش مصنوعی با موفقیت بارگذاری شد.")
except Exception as e:
    print(f"خطا در تنظیم مدل هوش مصنوعی: {e}")
    model = None

# ======================================================================
# بخش 4: توابع ربات (Bot Functions)
# ======================================================================

# --- توابع دستورات عمومی ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE user_id = ?", (user.id,))
    existing_user = cursor.fetchone()
    if not existing_user:
        cursor.execute("INSERT INTO users (user_id, first_name, username) VALUES (?, ?, ?)", (user.id, user.first_name, user.username))
        conn.commit()
    conn.close()

    # --- دکمه‌های جدید با چینش و ایموجی‌های بهتر ---
    keyboard = [
        [InlineKeyboardButton("🤖 پرسش از هوش مصنوعی", callback_data='ask_ai')],
        [InlineKeyboardButton("📚 آموزش انتخاب واحد", callback_data='entekhab_vahed_guide')],
        [InlineKeyboardButton("📜 راهنما", callback_data='help_menu'), InlineKeyboardButton("💡 درباره ما", callback_data='about_us')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(f"سلام {user.first_name}! به ربات هوشمند من خوش آمدید. لطفاً یک گزینه را انتخاب کنید:", reply_markup=reply_markup)

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    help_text = "دستورات موجود:\n/start - شروع مجدد\n/help - راهنما\n/info - اطلاعات شما\n/say - تکرار پیام\n/photo - دریافت عکس نمونه\n/feedback - ارسال نظر\n/users - (ادمین) نمایش کاربران\n/broadcast - (ادمین) ارسال پیام همگانی\n\nبرای سوال از هوش مصنوعی، فقط سوالتان را تایپ کنید."
    await update.message.reply_text(help_text)

async def info_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    info_text = f"اطلاعات شما:\n👤 نام: {user.first_name}\n🆔 آیدی عددی: {user.id}\n🗣 نام کاربری: @{user.username}"
    await update.message.reply_text(info_text)

async def say_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.args: await update.message.reply_text("لطفاً بعد از /say متنی بنویسید."); return
    await update.message.reply_text(" ".join(context.args))

async def photo_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    photo_url = "https://www.python.org/static/community_logos/python-logo-master-v3-TM.png"
    await update.message.reply_photo(photo=photo_url, caption="این لوگوی پایتون است!")

# --- توابع مکالمه برای /feedback ---
async def feedback_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("از شرکت در نظرسنجی متشکریم. لطفاً نظر خود را در مورد ربات بنویسید.\nبرای لغو /cancel را بزنید.")
    return GETTING_FEEDBACK

async def get_feedback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data['feedback'] = update.message.text
    await update.message.reply_text("ممنون از نظر شما. حالا لطفاً از ۱ تا ۵ به ربات امتیاز دهید.\nبرای لغو /cancel را بزنید.")
    return GETTING_RATING

async def get_rating(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    user_rating = update.message.text
    user_feedback = context.user_data.get('feedback', 'نظری ثبت نشده')
    print(f"نظر جدید دریافت شد: نظر='{user_feedback}', امتیاز='{user_rating}'")
    await update.message.reply_text(f"از شما متشکریم! نظر و امتیاز شما با موفقیت ثبت شد.\nبرای شروع مجدد /start را بزنید.")
    context.user_data.clear()
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("عملیات لغو شد. برای شروع مجدد /start را بزنید.")
    context.user_data.clear()
    return ConversationHandler.END

# --- توابع دستورات ادمین ---
async def users_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_user.id != ADMIN_USER_ID: await update.message.reply_text("شما اجازه دسترسی ندارید."); return
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT user_id, first_name, username FROM users")
    all_users = cursor.fetchall()
    conn.close()
    if not all_users: await update.message.reply_text("هنوز هیچ کاربری ثبت نشده است."); return
    response_text = f"تعداد کل کاربران: {len(all_users)}\n\n"
    for u in all_users: response_text += f"👤 نام: {u[1]}, آیدی: {u[0]}\n"
    await update.message.reply_text(response_text)

async def broadcast_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_user.id != ADMIN_USER_ID: await update.message.reply_text("شما اجازه دسترسی ندارید."); return
    message_to_broadcast = " ".join(context.args)
    if not message_to_broadcast: await update.message.reply_text("لطفاً متنی را برای ارسال بعد از /broadcast بنویسید."); return
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT user_id FROM users")
    all_users = cursor.fetchall()
    conn.close()
    if not all_users: await update.message.reply_text("هیچ کاربری برای ارسال پیام وجود ندارد."); return

    successful_sends, failed_sends = 0, 0
    await update.message.reply_text(f"در حال شروع ارسال پیام برای {len(all_users)} کاربر...")
    for user_tuple in all_users:
        try:
            await context.bot.send_message(chat_id=user_tuple[0], text=message_to_broadcast)
            successful_sends += 1
            await asyncio.sleep(0.1)
        except Exception as e:
            print(f"ارسال پیام به {user_tuple[0]} ناموفق بود: {e}")
            failed_sends += 1
    await update.message.reply_text(f"ارسال تمام شد.\n✅ موفق: {successful_sends}\n❌ ناموفق: {failed_sends}")

# --- توابع مدیریت پیام و دکمه ---
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    if query.data == 'entekhab_vahed_guide':
        video_file_id = 'BAACAgQAAxkBAAICMWiPtLdtBsPDcnpXBtikdCrR6jQDAAJ4GwACI2KBUCtaJYfuJI8aNgQ'
        caption = "آموزش انتخاب واحد"

        await context.bot.send_video(
            chat_id=query.message.chat_id,
            video=video_file_id,
            caption=caption
        )
        await query.edit_message_text("ویدیو ارسال شد. برای انتخاب گزینه‌های دیگر، از منوی اصلی استفاده کنید.")

    elif query.data == 'ask_ai':
        await query.edit_message_text(text="بسیار خب! سوال خود را تایپ و ارسال کنید.")

    elif query.data == 'about_us':
        await query.edit_message_text(text="این ربات با پایتون و هوش مصنوعی گوگل ساخته شده.")

    elif query.data == 'help_menu':
        await help_command(update.callback_query, context)
        await query.edit_message_text(text="لطفاً به پیام جدید ارسال شده مراجعه کنید.")

async def photo_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    photo_file = await update.message.photo[-1].get_file()
    response_text = f"ممنون {user.first_name}، عکس شما با آیدی زیر دریافت شد:\n`{photo_file.file_id}`"
    await update.message.reply_text(response_text, parse_mode='MarkdownV2')

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if model is None: await update.message.reply_text("مدل هوش مصنوعی بارگذاری نشده است."); return
    await update.message.reply_text("کمی صبر کنید، در حال فکر کردن...")
    try:
        ai_response = model.generate_content(update.message.text)
        response_text = ai_response.text
    except Exception as e:
        print(f"خطا در ارتباط با هوش مصنوعی: {e}")
        response_text = "مشکلی در ارتباط با هوش مصنوعی پیش آمده."
    await update.message.reply_text(response_text)

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    print(f"\nخطا: \n{context.error}\n")

# ======================================================================
# بخش 5: اجرای اصلی ربات (Main Execution)
# ======================================================================
def main() -> None:
    setup_database()
    application = Application.builder().token(TELEGRAM_TOKEN).read_timeout(30).connect_timeout(30).build()

    conv_handler = ConversationHandler(
        entry_points=[CommandHandler('feedback', feedback_start)],
        states={
            GETTING_FEEDBACK: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_feedback)],
            GETTING_RATING: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_rating)],
        },
        fallbacks=[CommandHandler('cancel', cancel)],
    )

    application.add_error_handler(error_handler)

    application.add_handler(conv_handler)

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("info", info_command))
    application.add_handler(CommandHandler("say", say_command))
    application.add_handler(CommandHandler("photo", photo_command))
    application.add_handler(CommandHandler("users", users_command))
    application.add_handler(CommandHandler("broadcast", broadcast_command))

    application.add_handler(CallbackQueryHandler(button_handler))

    application.add_handler(MessageHandler(filters.PHOTO, photo_handler))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print("ربات هوشمند با تمام قابلیت‌ها در حال اجراست...")
    application.run_polling()

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\nیک خطای مهم رخ داد! متن خطا:\n{e}")
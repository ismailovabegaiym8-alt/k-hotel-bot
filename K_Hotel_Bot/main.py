import os, sqlite3, logging
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, ConversationHandler, ContextTypes, filters

TOKEN=os.getenv("BOT_TOKEN")
ADMIN_CHAT_ID=os.getenv("ADMIN_CHAT_ID")
DB=os.getenv("DATABASE_PATH","k_hotel.db")
logging.basicConfig(level=logging.INFO)
CHECKIN,CHECKOUT,GUESTS,ROOM,NAME,PHONE=range(6)

def init_db():
    with sqlite3.connect(DB) as c:
        c.execute("""CREATE TABLE IF NOT EXISTS bookings(id INTEGER PRIMARY KEY, created TEXT, checkin TEXT, checkout TEXT, guests TEXT, room TEXT, name TEXT, phone TEXT, telegram_id INTEGER)""")

def menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🛎 Забронировать номер",callback_data="book")],
        [InlineKeyboardButton("🛏 Номера и услуги",callback_data="rooms")],
        [InlineKeyboardButton("📍 Расположение",callback_data="location")],
        [InlineKeyboardButton("☎️ Контакты",callback_data="contacts")],
        [InlineKeyboardButton("ℹ️ О K Hotel",callback_data="about")]
    ])

async def start(update:Update, context:ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("✨ Добро пожаловать в *K Hotel*!\n\nЗдесь вы можете узнать об отеле или отправить заявку на бронирование.\n\nВыберите действие 👇",parse_mode="Markdown",reply_markup=menu())

async def info(update:Update,context:ContextTypes.DEFAULT_TYPE):
    q=update.callback_query
    await q.answer()
    pages={
      "rooms":"🛏 *Номера и услуги*\n\nИнформация о категориях номеров, удобствах и ценах будет добавлена администрацией отеля. Наличие и стоимость уточняются перед подтверждением.",
      "location":"📍 *Расположение*\n\nАдрес и ссылка на карту будут добавлены после получения данных от отеля.",
      "contacts":"☎️ *Контакты*\n\nТелефон и WhatsApp администратора будут добавлены после получения контактных данных.",
      "about":"✨ *K Hotel*\n\nДобро пожаловать! Отправьте заявку на бронирование прямо в этом боте."
    }
    await q.message.reply_text(pages[q.data],parse_mode="Markdown",reply_markup=menu())
    return ConversationHandler.END

async def begin(update:Update,context:ContextTypes.DEFAULT_TYPE):
    q=update.callback_query
    await q.answer()
    await q.message.reply_text("🛎 Давайте оформим заявку! Напишите дату заезда (например, 20.12.2026).")
    return CHECKIN

async def checkin(update:Update,context:ContextTypes.DEFAULT_TYPE):
    context.user_data["checkin"]=update.message.text.strip()
    await update.message.reply_text("Укажите дату выезда (например, 22.12.2026).")
    return CHECKOUT

async def checkout(update:Update,context:ContextTypes.DEFAULT_TYPE):
    context.user_data["checkout"]=update.message.text.strip()
    await update.message.reply_text("Сколько гостей будет проживать? Например: 2 взрослых.")
    return GUESTS

async def guests(update:Update,context:ContextTypes.DEFAULT_TYPE):
    context.user_data["guests"]=update.message.text.strip()
    kb=InlineKeyboardMarkup([[InlineKeyboardButton("Одноместный",callback_data="r_single")],[InlineKeyboardButton("Двухместный",callback_data="r_double")],[InlineKeyboardButton("Семейный",callback_data="r_family")],[InlineKeyboardButton("Пока не знаю",callback_data="r_unsure")]])
    await update.message.reply_text("Выберите тип номера:",reply_markup=kb)
    return ROOM

async def room(update:Update,context:ContextTypes.DEFAULT_TYPE):
    q=update.callback_query
    await q.answer()
    context.user_data["room"]={"r_single":"Одноместный","r_double":"Двухместный","r_family":"Семейный","r_unsure":"Пока не знаю"}[q.data]
    await q.message.reply_text("Как вас зовут? Напишите имя и фамилию.")
    return NAME

async def name(update:Update,context:ContextTypes.DEFAULT_TYPE):
    context.user_data["name"]=update.message.text.strip()
    await update.message.reply_text("Оставьте номер телефона для связи.")
    return PHONE

async def phone(update:Update,context:ContextTypes.DEFAULT_TYPE):
    d=context.user_data
    d["phone"]=update.message.text.strip()
    u=update.effective_user
    with sqlite3.connect(DB) as c:
        cur=c.execute("INSERT INTO bookings(created,checkin,checkout,guests,room,name,phone,telegram_id) VALUES(?,?,?,?,?,?,?,?)",(datetime.now().isoformat(timespec="minutes"),d["checkin"],d["checkout"],d["guests"],d["room"],d["name"],d["phone"],u.id))
        bid=cur.lastrowid
    msg=(f"📩 *Новая заявка K Hotel №{bid}*\n\n👤 {d['name']}\n📅 Заезд: {d['checkin']}\n📅 Выезд: {d['checkout']}\n👥 Гости: {d['guests']}\n🛏 Номер: {d['room']}\n☎️ Телефон: {d['phone']}\n🆔 Telegram ID: {u.id}")
    if ADMIN_CHAT_ID:
        try: await context.bot.send_message(chat_id=int(ADMIN_CHAT_ID),text=msg,parse_mode="Markdown")
        except Exception: logging.exception("Admin notification failed")
    await update.message.reply_text(f"✅ *Заявка №{bid} отправлена!*\n\nАдминистратор свяжется с вами для подтверждения наличия номера и стоимости. Это пока не подтверждённая бронь.",parse_mode="Markdown",reply_markup=menu())
    context.user_data.clear()
    return ConversationHandler.END

async def cancel(update:Update,context:ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text("Заявка отменена. Нажмите /start, чтобы открыть меню.")
    return ConversationHandler.END

def main():
    if not TOKEN: raise RuntimeError("Set BOT_TOKEN environment variable")
    init_db()
    app=Application.builder().token(TOKEN).build()
    conv=ConversationHandler(entry_points=[CallbackQueryHandler(begin,pattern="^book$")],states={
      CHECKIN:[MessageHandler(filters.TEXT & ~filters.COMMAND,checkin)],
      CHECKOUT:[MessageHandler(filters.TEXT & ~filters.COMMAND,checkout)],
      GUESTS:[MessageHandler(filters.TEXT & ~filters.COMMAND,guests)],
      ROOM:[CallbackQueryHandler(room,pattern="^r_")],
      NAME:[MessageHandler(filters.TEXT & ~filters.COMMAND,name)],
      PHONE:[MessageHandler(filters.TEXT & ~filters.COMMAND,phone)]
    },fallbacks=[CommandHandler("cancel",cancel)],allow_reentry=True)
    app.add_handler(CommandHandler("start",start))
    app.add_handler(CommandHandler("help",start))
    app.add_handler(conv)
    app.add_handler(CallbackQueryHandler(info,pattern="^(rooms|location|contacts|about)$"))
    app.run_polling()

if __name__=="__main__": main()

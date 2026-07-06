import telebot
from telebot import types
import re

# ⚙️ НАСТРОЙКИ (твои данные)
TOKEN = "8833782752:AAF-R_vgSccYRJsase4idGugoYu71F2zJ2I"
ADMIN_IDS = [1098568965]  # можно добавить еще ID через запятую

bot = telebot.TeleBot(TOKEN)
user_data = {}
user_bookings = {}
booked_slots = {}
booking_enabled = True

MENU_BUTTONS = ["📅 Записаться", "📝 Моя запись", "❌ Отменить запись", "💅 Прайс-лист", "📞 Контакты", "ℹ️ О нас"]
SERVICES = {
    "1": "Наращивание",
    "2": "Покрытие (с укреплением)",
    "3": "Ремонт одного ногтя",
    "4": "Снятие",
    "5": "Дизайн",
    "6": "Фигурки"
}

def is_admin(chat_id):
    return chat_id in ADMIN_IDS

# ─── Клавиатуры ───
def get_main_keyboard(chat_id):
    """Главное меню с кнопкой админ-панели только для админов"""
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    for btn in MENU_BUTTONS:
        markup.add(types.KeyboardButton(btn))
    if is_admin(chat_id):
        markup.add(types.KeyboardButton("🔧 Админ-панель"))
    return markup

def get_services_keyboard():
    markup = types.InlineKeyboardMarkup(row_width=1)
    for num, name in SERVICES.items():
        markup.add(types.InlineKeyboardButton(f"➕ {name}", callback_data=f"add_{num}"))
    markup.add(types.InlineKeyboardButton("✅ ЗАВЕРШИТЬ ВЫБОР УСЛУГ", callback_data="finish_services"))
    return markup

def get_admin_panel_keyboard():
    """Кнопки в админ-панели"""
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("📋 Список записей", callback_data="apanel_bookings"),
        types.InlineKeyboardButton("❌ Удалить запись", callback_data="apanel_delete"),
        types.InlineKeyboardButton("🔄 Вкл/Выкл запись", callback_data="apanel_toggle"),
        types.InlineKeyboardButton("👥 Добавить админа", callback_data="apanel_add_admin"),
        types.InlineKeyboardButton("👤 Удалить админа", callback_data="apanel_remove_admin"),
        types.InlineKeyboardButton("🗑 Очистить все записи", callback_data="apanel_clear_all")
    )
    return markup

def clear_flow(chat_id):
    if chat_id in user_data:
        del user_data[chat_id]

def is_valid_date(day, month_name):
    month_days = {
        'января': 31, 'февраля': 29, 'марта': 31, 'апреля': 30,
        'мая': 31, 'июня': 30, 'июля': 31, 'августа': 31,
        'сентября': 30, 'октября': 31, 'ноября': 30, 'декабря': 31
    }
    max_day = month_days.get(month_name, 31)
    if month_name == 'февраля' and day > 29:
        return False
    return 1 <= day <= max_day

# ─── Старт ───
@bot.message_handler(commands=['start'])
def start(message):
    clear_flow(message.chat.id)
    bot.send_message(message.chat.id, "👋 Привет! Я бот помощник 💅 nailsnokti 🧞‍♀️",
                     reply_markup=get_main_keyboard(message.chat.id))

# ─── Обработка всех инлайн-кнопок ───
@bot.callback_query_handler(func=lambda call: True)
def callback_handler(call):
    chat_id = call.message.chat.id
    data = call.data

    # Админские колбэки
    if data.startswith("apanel_"):
        if not is_admin(chat_id):
            bot.answer_callback_query(call.id, "⛔ Нет доступа")
            return
        if data == "apanel_bookings":
            if not user_bookings:
                bot.answer_callback_query(call.id, "Нет записей")
                bot.send_message(chat_id, "📭 Нет активных записей.")
                return
            text = "📋 *Все записи:*\n\n"
            for uid, d in user_bookings.items():
                text += f"👤 {d['name']} | {d['date']}\n📞 {d['phone']}\n💅 {d['service']}\n\n"
            bot.send_message(chat_id, text, parse_mode="Markdown")
            bot.answer_callback_query(call.id)

        elif data == "apanel_delete":
            if not user_bookings:
                bot.answer_callback_query(call.id, "Нет записей для удаления")
                return
            markup = types.InlineKeyboardMarkup(row_width=1)
            for uid, d in user_bookings.items():
                btn_text = f"❌ {d['name']} ({d['date']})"
                markup.add(types.InlineKeyboardButton(btn_text, callback_data=f"del_{uid}"))
            markup.add(types.InlineKeyboardButton("◀ Назад", callback_data="apanel_back"))
            bot.edit_message_text("Выберите запись для удаления:", chat_id, call.message.message_id, reply_markup=markup)
            bot.answer_callback_query(call.id)

        elif data == "apanel_toggle":
            global booking_enabled
            booking_enabled = not booking_enabled
            status = "✅ включена" if booking_enabled else "❌ выключена"
            bot.send_message(chat_id, f"Запись теперь {status}.")
            bot.answer_callback_query(call.id)

        elif data == "apanel_add_admin":
            bot.send_message(chat_id, "Введите ID нового администратора (только число):")
            bot.register_next_step_handler(call.message, add_admin_step)
            bot.answer_callback_query(call.id)

        elif data == "apanel_remove_admin":
            if len(ADMIN_IDS) <= 1:
                bot.answer_callback_query(call.id, "Нельзя удалить последнего админа")
                return
            markup = types.InlineKeyboardMarkup(row_width=1)
            for aid in ADMIN_IDS:
                if aid != chat_id:
                    markup.add(types.InlineKeyboardButton(f"👤 {aid}", callback_data=f"remadmin_{aid}"))
            markup.add(types.InlineKeyboardButton("◀ Назад", callback_data="apanel_back"))
            bot.edit_message_text("Выберите админа для удаления:", chat_id, call.message.message_id, reply_markup=markup)
            bot.answer_callback_query(call.id)

        elif data == "apanel_clear_all":
            markup = types.InlineKeyboardMarkup()
            markup.add(
                types.InlineKeyboardButton("✅ Да, удалить всё", callback_data="confirm_clear"),
                types.InlineKeyboardButton("❌ Отмена", callback_data="cancel_clear")
            )
            bot.edit_message_text("⚠️ Удалить ВСЕ записи безвозвратно?", chat_id, call.message.message_id, reply_markup=markup)
            bot.answer_callback_query(call.id)

        elif data == "apanel_back":
            bot.edit_message_text("🔧 Админ-панель:", chat_id, call.message.message_id, reply_markup=get_admin_panel_keyboard())
            bot.answer_callback_query(call.id)
        return

    # Удаление конкретной записи
    if data.startswith("del_"):
        if not is_admin(chat_id):
            bot.answer_callback_query(call.id, "Нет прав")
            return
        uid = int(data.split("_")[1])
        if uid in user_bookings:
            slot_key = user_bookings[uid].get('date')
            if slot_key in booked_slots:
                del booked_slots[slot_key]
            name = user_bookings[uid]['name']
            del user_bookings[uid]
            bot.answer_callback_query(call.id, f"Запись {name} удалена")
            if not user_bookings:
                bot.edit_message_text("📭 Записей больше нет.", chat_id, call.message.message_id)
            else:
                markup = types.InlineKeyboardMarkup(row_width=1)
                for uid2, d in user_bookings.items():
                    markup.add(types.InlineKeyboardButton(f"❌ {d['name']} ({d['date']})", callback_data=f"del_{uid2}"))
                markup.add(types.InlineKeyboardButton("◀ Назад", callback_data="apanel_back"))
                bot.edit_message_text("Выберите запись для удаления:", chat_id, call.message.message_id, reply_markup=markup)
        else:
            bot.answer_callback_query(call.id, "Запись не найдена")
        return

    # Удаление админа
    if data.startswith("remadmin_"):
        if not is_admin(chat_id):
            bot.answer_callback_query(call.id, "Нет прав")
            return
        aid = int(data.split("_")[1])
        if aid in ADMIN_IDS and aid != chat_id:
            ADMIN_IDS.remove(aid)
            bot.answer_callback_query(call.id, f"Админ {aid} удалён")
            if len(ADMIN_IDS) <= 1:
                bot.edit_message_text("В системе только вы. Больше админов нет.", chat_id, call.message.message_id)
            else:
                markup = types.InlineKeyboardMarkup(row_width=1)
                for a in ADMIN_IDS:
                    if a != chat_id:
                        markup.add(types.InlineKeyboardButton(f"👤 {a}", callback_data=f"remadmin_{a}"))
                markup.add(types.InlineKeyboardButton("◀ Назад", callback_data="apanel_back"))
                bot.edit_message_text("Выберите админа для удаления:", chat_id, call.message.message_id, reply_markup=markup)
        else:
            bot.answer_callback_query(call.id, "Нельзя удалить этого админа")
        return

    # Подтверждение очистки
    if data == "confirm_clear":
        if not is_admin(chat_id):
            return
        count = len(user_bookings)
        user_bookings.clear()
        booked_slots.clear()
        bot.edit_message_text(f"✅ Удалено {count} записей.", chat_id, call.message.message_id)
        bot.answer_callback_query(call.id, "Готово")
        return
    if data == "cancel_clear":
        if not is_admin(chat_id):
            return
        bot.edit_message_text("❌ Очистка отменена.", chat_id, call.message.message_id)
        bot.answer_callback_query(call.id)
        return

    # Выбор услуг (обычные пользователи)
    if data.startswith("add_"):
        service_num = data.split("_")[1]
        service_name = SERVICES.get(service_num)
        if service_name:
            if 'services' not in user_data[chat_id]:
                user_data[chat_id]['services'] = []
            if service_name not in user_data[chat_id]['services']:
                user_data[chat_id]['services'].append(service_name)
                bot.answer_callback_query(call.id, f"✅ Добавлено: {service_name}")
            else:
                bot.answer_callback_query(call.id, f"⚠️ {service_name} уже выбрана")
        bot.edit_message_text("💅 Выбери услуги (можно несколько).\nКогда закончишь, нажми «ЗАВЕРШИТЬ ВЫБОР»:",
                              chat_id, call.message.message_id, reply_markup=get_services_keyboard())

    elif data == "finish_services":
        if chat_id not in user_data:
            bot.answer_callback_query(call.id, "Ошибка, начните заново")
            return
        services_list = user_data[chat_id].get('services', [])
        if not services_list:
            bot.answer_callback_query(call.id, "❌ Вы не выбрали ни одной услуги!")
            return
        user_data[chat_id]['service'] = ", ".join(services_list)
        bot.edit_message_text(f"✅ Выбрано: {user_data[chat_id]['service']}\n\n📅 Теперь укажи дату и время.\nФормат: 25 октября 15:00",
                              chat_id, call.message.message_id)
        bot.register_next_step_handler(call.message, process_date_step)

# ─── Обработка текстовых кнопок (основное меню) ───
@bot.message_handler(content_types=['text'])
def handle_menu(message):
    chat_id = message.chat.id
    text = message.text

    # Сброс процесса заполнения при нажатии кнопок меню
    allowed_menu = MENU_BUTTONS + (["🔧 Админ-панель"] if is_admin(chat_id) else [])
    if chat_id in user_data and text in allowed_menu:
        clear_flow(chat_id)

    if text == "📅 Записаться":
        if not booking_enabled:
            bot.send_message(chat_id, "❌ Запись временно приостановлена.")
            return
        user_data[chat_id] = {}
        bot.send_message(chat_id, "✨ Запись на маникюр\n\n👤 Как тебя зовут?")
        bot.register_next_step_handler(message, process_name_step)

    elif text == "📝 Моя запись":
        booking = user_bookings.get(chat_id)
        if booking:
            info = (
                f"📌 Твоя текущая запись:\n\n"
                f"👤 Имя: {booking['name']}\n"
                f"🎂 Возраст: {booking['age']}\n"
                f"📞 Телефон: {booking['phone']}\n"
                f"💅 Услуги: {booking['service']}\n"
                f"📅 Дата: {booking['date']}"
            )
            bot.send_message(chat_id, info)
        else:
            bot.send_message(chat_id, "ℹ️ У тебя пока нет активной записи.")

    elif text == "❌ Отменить запись":
        if chat_id in user_bookings:
            old = user_bookings[chat_id]
            slot_key = old.get('date')
            if slot_key in booked_slots:
                del booked_slots[slot_key]
            del user_bookings[chat_id]
            bot.send_message(chat_id, "✅ Твоя запись отменена.", reply_markup=get_main_keyboard(chat_id))
            for aid in ADMIN_IDS:
                try:
                    bot.send_message(aid, f"❌ Отмена: {old['name']} на {slot_key}")
                except:
                    pass
        else:
            clear_flow(chat_id)
            bot.send_message(chat_id, "✅ Процесс отменён.", reply_markup=get_main_keyboard(chat_id))

    elif text == "💅 Прайс-лист":
        try:
            with open('pricelist.jpg', 'rb') as photo:
                bot.send_photo(chat_id, photo, caption="📋 Наш прайс-лист!")
        except FileNotFoundError:
            bot.send_message(chat_id, "❌ Картинка pricelist.jpg не найдена.")

    elif text == "📞 Контакты":
        bot.send_message(chat_id, "📞 Телеграм: @kas4gona")

    elif text == "ℹ️ О нас":
        bot.send_message(chat_id,
            "📍 Наш адрес: г. Москва, Дмитровское шоссе 46к1\n"
            "📞 Телефон: +7 966 010 55 33\n"
            "⏰ Работаю: с 14:30 до 15:00, длительность 3-4 часа")

    elif text == "🔧 Админ-панель" and is_admin(chat_id):
        bot.send_message(chat_id, "🔧 Админ-панель:", reply_markup=get_admin_panel_keyboard())

    else:
        if chat_id not in user_data:
            bot.send_message(chat_id, "❓ Используй кнопки внизу 👇", reply_markup=get_main_keyboard(chat_id))

# ─── Шаги записи ───
def process_name_step(message):
    chat_id = message.chat.id
    text = message.text.strip()
    if text in MENU_BUTTONS or (text == "🔧 Админ-панель" and is_admin(chat_id)):
        clear_flow(chat_id)
        handle_menu(message)
        return
    if not text:
        bot.send_message(chat_id, "❓ Имя не может быть пустым.")
        bot.register_next_step_handler(message, process_name_step)
        return
    user_data[chat_id]['name'] = text
    bot.send_message(chat_id, f"Приятно познакомиться, {text}! 😊\n\n🎂 Сколько тебе лет? (от 14 лет)")
    bot.register_next_step_handler(message, process_age_step)

def process_age_step(message):
    chat_id = message.chat.id
    text = message.text.strip()
    if text in MENU_BUTTONS or (text == "🔧 Админ-панель" and is_admin(chat_id)):
        clear_flow(chat_id)
        handle_menu(message)
        return
    try:
        age = int(text)
        if age < 14:
            bot.send_message(chat_id, "❌ Мы работаем с клиентами от 14 лет.")
            clear_flow(chat_id)
            return
        user_data[chat_id]['age'] = age
    except ValueError:
        bot.send_message(chat_id, "❓ Введи возраст цифрами (например: 18).")
        bot.register_next_step_handler(message, process_age_step)
        return
    bot.send_message(chat_id, "📞 Напиши номер телефона\n(например: +7 999 123 45 67)")
    bot.register_next_step_handler(message, process_phone_step)

def process_phone_step(message):
    chat_id = message.chat.id
    text = message.text.strip()
    if text in MENU_BUTTONS or (text == "🔧 Админ-панель" and is_admin(chat_id)):
        clear_flow(chat_id)
        handle_menu(message)
        return
    if not re.match(r'^\+7\s?\d{3}\s?\d{3}\s?\d{2}\s?\d{2}$', text):
        bot.send_message(chat_id, "❌ Неверный формат. Введите в формате +7 999 123 45 67")
        bot.register_next_step_handler(message, process_phone_step)
        return
    user_data[chat_id]['phone'] = text
    bot.send_message(chat_id, "💅 Выбери услуги (можно несколько):", reply_markup=get_services_keyboard())

def process_date_step(message):
    chat_id = message.chat.id
    text = message.text.strip().lower().replace(' в ', ' ')
    if text in MENU_BUTTONS or (text == "🔧 Админ-панель" and is_admin(chat_id)):
        clear_flow(chat_id)
        handle_menu(message)
        return
    match = re.match(r'^(\d{1,2})\s+([а-яё]+)\s+(\d{1,2}):(\d{2})$', text)
    if not match:
        bot.send_message(chat_id, "❌ Формат: 25 октября 15:00")
        bot.register_next_step_handler(message, process_date_step)
        return
    day, month_name, hour_str, min_str = match.groups()
    day = int(day)
    hour = int(hour_str)
    minute = int(min_str)
    months = {'января':1, 'февраля':2, 'марта':3, 'апреля':4, 'мая':5, 'июня':6,
              'июля':7, 'августа':8, 'сентября':9, 'октября':10, 'ноября':11, 'декабря':12}
    if month_name not in months:
        bot.send_message(chat_id, "❌ Неверный месяц.")
        bot.register_next_step_handler(message, process_date_step)
        return
    if not is_valid_date(day, month_name):
        bot.send_message(chat_id, "❌ Такой даты не существует.")
        bot.register_next_step_handler(message, process_date_step)
        return
    if not (hour == 14 and minute >= 30) and hour != 15:
        bot.send_message(chat_id, "❌ Мы работаем только с 14:30 до 15:00.")
        bot.register_next_step_handler(message, process_date_step)
        return
    slot_key = f"{day} {month_name} {hour_str}:{min_str}"
    if slot_key in booked_slots:
        bot.send_message(chat_id, f"❌ Время {slot_key} уже занято.")
        bot.register_next_step_handler(message, process_date_step)
        return
    user_data[chat_id]['date'] = slot_key
    data = user_data[chat_id]
    booked_slots[slot_key] = chat_id
    user_bookings[chat_id] = data
    final_msg = (
        f"✅ Ты успешно записан(а)!\n\n"
        f"👤 Имя: {data['name']}\n"
        f"🎂 Возраст: {data['age']}\n"
        f"📞 Телефон: {data['phone']}\n"
        f"💅 Услуги: {data['service']}\n"
        f"📅 Дата: {data['date']}\n\n"
        f"Ждём тебя! 💖✨"
    )
    bot.send_message(chat_id, final_msg, reply_markup=get_main_keyboard(chat_id))
    username = message.from_user.username
    username_tag = f"@{username}" if username else "не указан"
    for aid in ADMIN_IDS:
        try:
            bot.send_message(aid, f"🔔 НОВАЯ ЗАПИСЬ!\n👤 {data['name']}\n📅 {data['date']}\n📞 {data['phone']}\n💅 {data['service']}\n🌐 {username_tag}")
        except:
            pass
    clear_flow(chat_id)

def add_admin_step(message):
    chat_id = message.chat.id
    if not is_admin(chat_id):
        return
    try:
        new_id = int(message.text.strip())
        if new_id not in ADMIN_IDS:
            ADMIN_IDS.append(new_id)
            bot.send_message(chat_id, f"✅ Админ {new_id} добавлен.")
        else:
            bot.send_message(chat_id, "⚠️ Этот ID уже в списке администраторов.")
    except ValueError:
        bot.send_message(chat_id, "❌ Введите корректный числовой ID.")

if __name__ == '__main__':
    print("🤖 Бот запущен...")
    bot.infinity_polling()
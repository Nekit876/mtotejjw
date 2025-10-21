import asyncio
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
import time
import sqlite3
import re
import os

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Конфигурация
ADMIN_ID = 5879544164  # Ваш Telegram ID
MAX_URL = "https://web.max.ru"
DATABASE_FILE = "bot_data.db"
BOT_TOKEN = "8230223600:AAHjguSZXzEG1bNX0WIPX7scTddSVdc5SFU"

# Инициализация базы данных
def init_db():
    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS admin_settings (
            id INTEGER PRIMARY KEY,
            phone_number TEXT,
            is_authenticated INTEGER DEFAULT 0
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS selected_chats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_name TEXT,
            chat_id TEXT
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS subscribers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER UNIQUE,
            username TEXT
        )
    ''')
    
    conn.commit()
    conn.close()

def save_admin_phone(phone):
    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    cursor.execute('INSERT OR REPLACE INTO admin_settings (id, phone_number, is_authenticated) VALUES (1, ?, 0)', (phone,))
    conn.commit()
    conn.close()

def get_admin_phone():
    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    cursor.execute('SELECT phone_number FROM admin_settings WHERE id = 1')
    result = cursor.fetchone()
    conn.close()
    return result[0] if result else None

def set_authenticated(status):
    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    cursor.execute('UPDATE admin_settings SET is_authenticated = ? WHERE id = 1', (1 if status else 0,))
    conn.commit()
    conn.close()

def is_authenticated():
    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    cursor.execute('SELECT is_authenticated FROM admin_settings WHERE id = 1')
    result = cursor.fetchone()
    conn.close()
    return result[0] if result else 0

def save_selected_chat(chat_name, chat_id):
    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    cursor.execute('DELETE FROM selected_chats')
    cursor.execute('INSERT INTO selected_chats (chat_name, chat_id) VALUES (?, ?)', (chat_name, chat_id))
    conn.commit()
    conn.close()

def get_selected_chats():
    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    cursor.execute('SELECT chat_name, chat_id FROM selected_chats')
    result = cursor.fetchall()
    conn.close()
    return result

def add_subscriber(user_id, username):
    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    cursor.execute('INSERT OR IGNORE INTO subscribers (user_id, username) VALUES (?, ?)', (user_id, username))
    conn.commit()
    conn.close()

def remove_subscriber(user_id):
    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    cursor.execute('DELETE FROM subscribers WHERE user_id = ?', (user_id,))
    conn.commit()
    conn.close()

def get_subscribers():
    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    cursor.execute('SELECT user_id FROM subscribers')
    result = [row[0] for row in cursor.fetchall()]
    conn.close()
    return result

def is_subscribed(user_id):
    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    cursor.execute('SELECT 1 FROM subscribers WHERE user_id = ?', (user_id,))
    result = cursor.fetchone() is not None
    conn.close()
    return result

class MaxBot:
    def __init__(self):
        self.driver = None
        self.is_authenticated = False
        
    def init_browser(self):
        try:
            chrome_options = Options()
            chrome_options.add_argument("--no-sandbox")
            chrome_options.add_argument("--disable-dev-shm-usage")
            chrome_options.add_argument("--disable-blink-features=AutomationControlled")
            chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
            chrome_options.add_experimental_option('useAutomationExtension', False)
            chrome_options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
            
            service = Service(ChromeDriverManager().install())
            self.driver = webdriver.Chrome(service=service, options=chrome_options)
            self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            
            self.driver.get(MAX_URL)
            logger.info("Браузер успешно инициализирован")
            return True
        except Exception as e:
            logger.error(f"Ошибка инициализации браузера: {e}")
            return False
        
    def login_with_phone(self, phone_number):
        try:
            if not self.init_browser():
                return False
                
            logger.info("Ожидаем появления поля для телефона...")
            time.sleep(3)
            
            # Пробуем разные селекторы для поля телефона
            phone_selectors = [
                "input[type='tel']",
                "input[type='text']",
                "input[placeholder*='телефон']",
                "input[placeholder*='phone']",
                "input[name*='phone']",
                "input"
            ]
            
            phone_input = None
            for selector in phone_selectors:
                try:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    for element in elements:
                        if element.is_displayed() and element.is_enabled():
                            phone_input = element
                            break
                    if phone_input:
                        break
                except:
                    continue
            
            if not phone_input:
                logger.error("Не найдено поле для ввода телефона")
                return False
                
            logger.info("Поле для телефона найдено, вводим номер...")
            phone_input.clear()
            phone_input.send_keys(phone_number)
            
            # Ищем кнопку отправки
            buttons = self.driver.find_elements(By.TAG_NAME, "button")
            for button in buttons:
                if button.is_displayed() and button.is_enabled():
                    button_text = button.text.lower()
                    if any(word in button_text for word in ['продолжить', 'далее', 'войти', 'continue', 'next', 'отправить']):
                        button.click()
                        logger.info("Кнопка найдена и нажата")
                        return True
            
            # Если не нашли по тексту, пробуем первую активную кнопку
            for button in buttons:
                if button.is_displayed() and button.is_enabled():
                    button.click()
                    logger.info("Нажата первая доступная кнопка")
                    return True
                    
            return False
            
        except Exception as e:
            logger.error(f"Ошибка при вводе телефона: {e}")
            return False
    
    def enter_sms_code(self, code):
        try:
            logger.info("Ожидаем поле для ввода кода...")
            time.sleep(3)
            
            # Пробуем разные селекторы для поля кода
            code_selectors = [
                "input[type='text']",
                "input[inputmode='numeric']",
                "input[placeholder*='код']",
                "input[placeholder*='code']",
                "input[type='number']",
                "input"
            ]
            
            code_input = None
            for selector in code_selectors:
                try:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    for element in elements:
                        if element.is_displayed() and element.is_enabled():
                            # Проверяем, что это поле для кода (обычно короткое)
                            if element.get_attribute('maxlength') in ['4', '5', '6']:
                                code_input = element
                                break
                    if code_input:
                        break
                except:
                    continue
            
            if not code_input:
                # Если не нашли по атрибутам, берем первое поле после телефона
                try:
                    inputs = self.driver.find_elements(By.CSS_SELECTOR, "input")
                    for inp in inputs:
                        if inp.is_displayed() and inp.is_enabled():
                            code_input = inp
                            break
                except:
                    pass
            
            if not code_input:
                logger.error("Не найдено поле для ввода кода")
                return False
                
            logger.info("Поле для кода найдено, вводим код...")
            code_input.clear()
            code_input.send_keys(code)
            
            # Ищем кнопку подтверждения
            buttons = self.driver.find_elements(By.TAG_NAME, "button")
            for button in buttons:
                if button.is_displayed() and button.is_enabled():
                    button_text = button.text.lower()
                    if any(word in button_text for word in ['продолжить', 'подтвердить', 'confirm', 'verify', 'войти', 'enter']):
                        button.click()
                        logger.info("Кнопка подтверждения найдена и нажата")
                        break
            
            # Ждем успешной авторизации (появление списка чатов)
            time.sleep(5)
            
            # Проверяем, что авторизация прошла успешно
            if "чат" in self.driver.page_source.lower() or "conversation" in self.driver.page_source.lower():
                self.is_authenticated = True
                set_authenticated(True)
                logger.info("Авторизация успешна!")
                return True
            else:
                logger.error("Авторизация не удалась")
                return False
            
        except Exception as e:
            logger.error(f"Ошибка при вводе кода: {e}")
            return False
    
    def get_chats_list(self):
        try:
            if not self.is_authenticated:
                return []
                
            logger.info("Получаем список чатов...")
            time.sleep(3)
            
            # Пробуем найти элементы чатов
            chats = []
            
            # Ищем по различным селекторам
            selectors = [
                "div[role='button']",
                "li",
                "div",
                "span"
            ]
            
            for selector in selectors:
                try:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    for element in elements[:30]:  # Проверяем первые 30 элементов
                        try:
                            text = element.text.strip()
                            # Отбираем только осмысленные названия чатов
                            if (text and 
                                2 < len(text) < 50 and 
                                not any(word in text.lower() for word in ['search', 'поиск', 'настройки', 'settings']) and
                                not text.isdigit()):
                                chats.append(text)
                        except:
                            continue
                except:
                    continue
            
            # Убираем дубликаты и возвращаем
            unique_chats = list(set(chats))
            logger.info(f"Найдено чатов: {len(unique_chats)}")
            return unique_chats[:10]
            
        except Exception as e:
            logger.error(f"Ошибка при получении списка чатов: {e}")
            return []
    
    def select_chat(self, chat_name):
        try:
            logger.info(f"Пытаемся выбрать чат: {chat_name}")
            
            # Ищем элемент с текстом чата
            selectors = ["div", "li", "span"]
            
            for selector in selectors:
                try:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    for element in elements:
                        try:
                            if element.text.strip() == chat_name:
                                self.driver.execute_script("arguments[0].scrollIntoView();", element)
                                time.sleep(1)
                                element.click()
                                logger.info(f"Чат '{chat_name}' выбран!")
                                time.sleep(3)
                                return True
                        except:
                            continue
                except:
                    continue
                    
            return False
            
        except Exception as e:
            logger.error(f"Ошибка при выборе чата: {e}")
            return False
    
    def get_new_messages(self):
        try:
            if not self.is_authenticated:
                return []
                
            # Пробуем найти сообщения
            messages = []
            selectors = ["div", "span", "p"]
            
            for selector in selectors:
                try:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    for element in elements[-20:]:  # Последние 20 элементов
                        try:
                            text = element.text.strip()
                            if text and len(text) > 10 and len(text) < 500:
                                # Проверяем, что это похоже на сообщение
                                if any(char in text for char in [':', '-', '>']):
                                    messages.append(text)
                        except:
                            continue
                except:
                    continue
            
            return messages[-5:]  # Последние 5 сообщений
            
        except Exception as e:
            logger.error(f"Ошибка при получении сообщений: {e}")
            return []

# Глобальный экземпляр бота Max
max_bot = MaxBot()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    
    if user.id == ADMIN_ID:
        keyboard = [
            [InlineKeyboardButton("📱 Авторизация в Max", callback_data="auth")],
            [InlineKeyboardButton("💬 Выбрать чат", callback_data="select_chat")],
            [InlineKeyboardButton("🔄 Статус системы", callback_data="status")],
            [InlineKeyboardButton("⚡ Запустить трансляцию", callback_data="start_broadcast")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_html(
            f"👑 <b>Панель администратора</b>\n\n"
            f"Привет, {user.mention_html()}!\n"
            f"Управляйте трансляцией сообщений из Max",
            reply_markup=reply_markup
        )
    else:
        if is_subscribed(user.id):
            keyboard = [
                [InlineKeyboardButton("❌ Отписаться", callback_data="unsubscribe")],
                [InlineKeyboardButton("ℹ️ Статус", callback_data="user_status")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await update.message.reply_html(
                f"👋 Привет, {user.mention_html()}!\n\n"
                f"✅ Вы подписаны на трансляцию сообщений из Max.",
                reply_markup=reply_markup
            )
        else:
            keyboard = [
                [InlineKeyboardButton("✅ Подписаться", callback_data="subscribe")],
                [InlineKeyboardButton("ℹ️ Информация", callback_data="info")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await update.message.reply_html(
                f"👋 Привет, {user.mention_html()}!\n\n"
                f"🤖 <b>Бот трансляции сообщений из Max</b>",
                reply_markup=reply_markup
            )

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    data = query.data
    
    if user_id == ADMIN_ID:
        if data == "auth":
            context.user_data['awaiting_phone'] = True
            await query.edit_message_text(
                "📱 <b>Авторизация в Max</b>\n\n"
                "Введите ваш номер телефона для Max:\n"
                "Формат: +7XXXXXXXXXX или 8XXXXXXXXXX\n\n"
                "Пример: <code>+79123456789</code>",
                parse_mode='HTML'
            )
            
        elif data == "select_chat":
            if not max_bot.is_authenticated:
                await query.edit_message_text("❌ Сначала выполните авторизацию в Max.")
                return
                
            await query.edit_message_text("🔄 Получаю список чатов...")
            chats = max_bot.get_chats_list()
            
            if not chats:
                await query.edit_message_text("❌ Не удалось получить чаты. Проверьте авторизацию.")
                return
                
            keyboard = []
            for chat in chats:
                keyboard.append([InlineKeyboardButton(f"💬 {chat}", callback_data=f"select_{chat}")])
            keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data="back_admin")])
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            await query.edit_message_text(
                "💬 <b>Выберите чат для трансляции:</b>",
                parse_mode='HTML',
                reply_markup=reply_markup
            )
            
        elif data.startswith("select_"):
            chat_name = data[7:]
            await query.edit_message_text(f"🔄 Выбираю чат '{chat_name}'...")
            
            if max_bot.select_chat(chat_name):
                save_selected_chat(chat_name, "active")
                await query.edit_message_text(f"✅ Чат '{chat_name}' выбран для трансляции!")
            else:
                await query.edit_message_text(f"❌ Не удалось выбрать чат '{chat_name}'")
                
        elif data == "status":
            phone = get_admin_phone()
            chats = get_selected_chats()
            subscribers_count = len(get_subscribers())
            auth_status = "✅ Авторизован" if max_bot.is_authenticated else "❌ Не авторизован"
            
            status_text = (
                f"⚡ <b>Статус системы</b>\n\n"
                f"📱 Номер: {phone or 'Не установлен'}\n"
                f"🔐 {auth_status}\n"
                f"💬 Чаты: {len(chats)}\n"
                f"👥 Подписчиков: {subscribers_count}"
            )
            
           keyboard = [
                [InlineKeyboardButton("🔄 Обновить", callback_data="status")],
                [InlineKeyboardButton("🔙 Назад", callback_data="back_admin")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            await query.edit_message_text(status_text, parse_mode='HTML', reply_markup=reply_markup)
            
        elif data == "start_broadcast":
            if not max_bot.is_authenticated or not get_selected_chats():
                await query.edit_message_text("❌ Сначала выполните авторизацию и выберите чат.")
                return
                
            await query.edit_message_text("🔄 Запускаю трансляцию сообщений...")
            asyncio.create_task(broadcast_messages(context))
            await query.edit_message_text("✅ Трансляция запущена! Новые сообщения будут отправляться подписчикам.")
            
        elif data == "back_admin":
            keyboard = [
                [InlineKeyboardButton("📱 Авторизация в Max", callback_data="auth")],
                [InlineKeyboardButton("💬 Выбрать чат", callback_data="select_chat")],
                [InlineKeyboardButton("🔄 Статус системы", callback_data="status")],
                [InlineKeyboardButton("⚡ Запустить трансляцию", callback_data="start_broadcast")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            await query.edit_message_text("👑 <b>Панель администратора</b>", parse_mode='HTML', reply_markup=reply_markup)
    
    else:
        if data == "subscribe":
            add_subscriber(user_id, query.from_user.username or query.from_user.first_name)
            keyboard = [[InlineKeyboardButton("❌ Отписаться", callback_data="unsubscribe")]]
            reply_markup = InlineKeyboardMarkup(keyboard)
            await query.edit_message_text(
                "✅ <b>Вы подписаны!</b>\n\n"
                "Теперь вы будете получать сообщения из Max.",
                parse_mode='HTML',
                reply_markup=reply_markup
            )
            
        elif data == "unsubscribe":
            remove_subscriber(user_id)
            keyboard = [[InlineKeyboardButton("✅ Подписаться", callback_data="subscribe")]]
            reply_markup = InlineKeyboardMarkup(keyboard)
            await query.edit_message_text(
                "❌ <b>Вы отписались</b>\n\n"
                "Вы больше не будете получать сообщения.",
                parse_mode='HTML',
                reply_markup=reply_markup
            )
            
        elif data == "user_status":
            status = "✅ Подписан" if is_subscribed(user_id) else "❌ Не подписан"
            await query.edit_message_text(f"📊 Ваш статус: {status}")
            
        elif data == "info":
            await query.edit_message_text(
                "ℹ️ <b>Информация о боте</b>\n\n"
                "Этот бот транслирует сообщения из мессенджера Max в Telegram.",
                parse_mode='HTML'
            )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if user_id == ADMIN_ID:
        if context.user_data.get('awaiting_phone'):
            phone = update.message.text
            if re.match(r'^(\+7|8)\d{10}$', phone):
                save_admin_phone(phone)
                context.user_data['awaiting_phone'] = False
                
                await update.message.reply_text("📱 Номер принят! Запрашиваю код...")
                
                if max_bot.login_with_phone(phone):
                    await update.message.reply_text("✅ Код отправлен на ваш номер! Введите код из SMS:")
                    context.user_data['awaiting_code'] = True
                else:
                    await update.message.reply_text("❌ Ошибка при отправке номера. Попробуйте еще раз.")
            else:
                await update.message.reply_text("❌ Неверный формат номера. Используйте +7XXXXXXXXXX или 8XXXXXXXXXX")
                
        elif context.user_data.get('awaiting_code'):
            code = update.message.text.strip()
            if code.isdigit() and 4 <= len(code) <= 6:
                if max_bot.enter_sms_code(code):
                    context.user_data['awaiting_code'] = False
                    await update.message.reply_text("✅ Авторизация успешна! Теперь выберите чат для трансляции.")
                else:
                    await update.message.reply_text("❌ Неверный код или ошибка авторизации. Попробуйте еще раз:")
            else:
                await update.message.reply_text("❌ Код должен состоять из 4-6 цифр. Попробуйте еще раз:")

async def broadcast_messages(context: ContextTypes.DEFAULT_TYPE):
    """Трансляция новых сообщений подписчикам"""
    last_messages = set()
    
    while True:
        try:
            if max_bot.is_authenticated:
                messages = max_bot.get_new_messages()
                current_messages = set(messages)
                new_messages = current_messages - last_messages
                
                if new_messages:
                    subscribers = get_subscribers()
                    for message in new_messages:
                        for user_id in subscribers:
                            try:
                                await context.bot.send_message(
                                    user_id,
                                    f"💬 <b>Новое сообщение из Max:</b>\n\n{message}",
                                    parse_mode='HTML'
                                )
                                logger.info(f"Сообщение отправлено пользователю {user_id}")
                            except Exception as e:
                                logger.error(f"Ошибка отправки пользователю {user_id}: {e}")
                
                last_messages = current_messages
            
            await asyncio.sleep(15)  # Проверяем каждые 15 секунд
            
        except Exception as e:
            logger.error(f"Ошибка в трансляции: {e}")
            await asyncio.sleep(30)

def main():
    init_db()
    max_bot.is_authenticated = bool(is_authenticated())
    
    application = Application.builder().token(BOT_TOKEN).build()
    
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CallbackQueryHandler(button_handler))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    print("🟢 Бот запущен!")
    print(f"👑 Администратор: {ADMIN_ID}")
    print("🤖 Ожидаю команды /start ...")
    
    application.run_polling()

if __name__ == "__main__":
    main()
     
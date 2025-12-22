import os
import asyncio
import sqlite3
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, FSInputFile
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
import logging

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# === ПЕРЕМЕННЫЕ ОКРУЖЕНИЯ ===
BOT_TOKEN = os.environ['BOT_TOKEN']  # Обязательное значение

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# Определяем состояния FSM
class UserStates(StatesGroup):
    waiting_start = State()
    playing = State()
    fake_roulette = State()
    completed = State()

# Настройка базы данных (SQLite для Railway)
def init_db():
    try:
        conn = sqlite3.connect('quest.db')
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                current_level INTEGER DEFAULT 0,
                completed BOOLEAN DEFAULT 0,
                hints_used TEXT DEFAULT ''
            )
        ''')
        conn.commit()
        cursor.close()
        conn.close()
        print("✅ SQLite база данных создана/обновлена")
    except Exception as e:
        logger.error(f"❌ Ошибка при создании базы данных: {e}")
        raise

# Функция для сброса прогресса пользователя
def reset_user_progress(user_id):
    try:
        conn = sqlite3.connect('quest.db')
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE users SET current_level = 0, completed = 0, hints_used = '' WHERE user_id = ?",
            (user_id,)
        )
        conn.commit()
        cursor.close()
        conn.close()
        print(f"🔄 Прогресс пользователя {user_id} сброшен")
    except Exception as e:
        logger.error(f"❌ Ошибка при сбросе прогресса: {e}")
        raise

# Задания с поддержкой разных типов контента и подсказок
QUESTIONS = [
    {
        "text": "🎅 ВВЕДИ ПАРОЛЬ:\n\n",
        "answer": "ЯХРОМА2026",
        "type": "text",
        "hint": "\n\n💡 Подсказка: МАЧОДАЧОХАУС"
    },
    {
        "text": "🎅 ПЕРВОЕ ЗАДАНИЕ:\n\nПослушай внимательно что же играет в санях у Деда Мороза по дороге к вам!\n\nСколько деревьев ты насчитал?",
        "answer": "20",
        "audio": "Дорогие детишки.mp3",
        "type": "audio",
        "hint": "\n\n💡 Подсказка: Будь внимателен в конце!"
    },
    {
        "text": "МОЖЕТ ЭТО БРАГА ИЛИ ЭТО БАОБАБ\nЛадно ладно...\n\n🎯 ВТОРОЕ ЗАДАНИЕ:\n\nДед Мороз сказал, что потерял всех своих оленей и поэтому полетел развозить подарки на мухах.\n\nСколько мух ему понадобилось, чтобы долететь до Яхромы и доставить тебе подарок?",
        "answer": "100500",
        "photo": "yahroma.jpg",
        "type": "spoiler_photo",
        "hint": "\n\n💡 Подсказка:  Отличительная черта шоу — обильное присутствие нецензурной брани практически во всех выпусках, а также ковёр с леопардовым окрасом в качестве фона."
    },
    {
        "text": "Все мухи попадают в рай, а рай надходится по адресу:\nЖСК Дельта-М, 77, деревня Астрецово, Дмитровский муниципальный округ, Московская область\n\n🎁 ТРЕТЬЕ ЗАДАНИЕ:\n\nДедушка уточняет, туда ли он доставил подарок.\nНапиши ему координаты, чтобы он сверил!",
        "answer": "56.299401, 37.445410",
        "type": "text",
        "hint": "\n\n💡 Подсказка: Координаты вида: 11.222222, 33.444444"
    },
    {
        "text": "Ты молодец! Клад доставлен точно в корды\nГлавное снять его в касание!\n\n🎁 ЧЕТВЕРТОЕ ЗАДАНИЕ:\n\nВот те на те, а как же можно забыть про Снегурочку!\nТебе предстоит узнать, как же ласково она называет Дедушку Мороза.",
        "answer": "ты моя мразь седая",
        "photo": "rebus.jpg",
        "type": "spoiler_photo",
        "hint": "\n\n💡 Подсказка: Не все так просто! Думаю стоит добавить <седая> в конец"
    },
    {
        "text": "Чем же он заслужил такое прозвище?\n\n❄️ ПЯТОЕ ЗАДАНИЕ:\n\nВ предверии новогодней ночи Ежик, Котик, Зебра, Лягушка и Мышонок совсем запутались.\nПомоги животным разобраться!",
        "answer": "27893",
        "photo": "maze.jpg",
        "type": "spoiler_photo",
        "hint": "\n\n💡 Подсказка: Ответ нужно дать одним числом в соответствии с порядком животных!\nНапример:92415"
    },
    {
        "text": "Ты молодец! Помог животным разобраться, кто чем будет рыгать в новогоднюю ночь!\nЖабе долсталась девяточка))\n\n🎰 ШЕСТОЕ ЗАДАНИЕ (РУЛЕТКА УДАЧИ):\n\nОказалось что жирный уеба всех обманул с оленями, он их проебал в слотах!\nПомоги вернуть оленей!\n\nПравила:\n• Нажимай '🎰 Крутануть слот' сколько угодно раз\n• Необходимо словить 3 одинаковых!\n•Удачи! Да помогут тебе подсказки! 🍀",
        "type": "fake_roulette",
        "dice_type": "🎰",
        "answer": "пизда оленям"  # Секретный ответ из подсказки
    },
    {
        "text": "Как ты уже понял, додеп будет в мухах\n#депплюсдодеп #старыйлудоман #гдеподарки\n\n🎉 СЕДЬМОЕ ЗАДАНИЕ:\n\nСтарый совсем поплохел, память уже не та, да и силы подводят.\nВот бы попросить у кого-нибудь Помощь.",
        "answer": "ПОДАРОК",
        "type": "text",
        "hint": "\n\n💡 Подсказка: ❓ Помощь"
    },
    {
        "text": "Умница!\n\n🎅 ВОСЬМОЕ ЗАДАНИЕ:\n\nЭльфы прислали нам фото с завода производства игрушек, седая залупа держит их в рабстве.\nПомоги полиции понять, кто в заложниках.\nОтвет дай в первых буквах имени эльфов по порядку!",
        "answer": "ДИССКИА",
        "photo": "elf.jpg",
        "type": "spoiler_photo",
        "hint": "\n\n💡 Подсказка: Ответ вида: АИИССГ"
    },
    {
        "text": "Отлично, теперь товарищ майор знает, кого нужно спасти!\n\n❄️ ДЕВЯТОЕ ЗАДАНИЕ:\n\nОказывается, некоторые из эльфов были в сексуальном рабстве у Дедушки..\nРассекреченные кадры Эпштейна показывают, чьи попки постардали.",
        "answer": "ИАССА",
        "photo": "pop.jpg",
        "type": "spoiler_photo",
        "hint": "\n\n💡 Подсказка: Ответ вида: АИИССГ"
    },
    {
        "text": "Бессовесный ты пидиди!>\n\n🎅 ДЕСЯТОЕ ЗАДАНИЕ:\n\nПоследнее задание поищи в пинг-понг комнате.\nНайди два шарика с цифрами и соедени их, чтобы получить ответ.",
        "answer": "26",
        "type": "text",
        "hint": "\n\n💡 Подсказка: Епт найди 2 шарика и введи ответ"
    },
    {
        "text": "🏆 ФИНАЛ!\n\nПоздравляю! Ты прошел весь квест!\nНаступающий 2026 год будет для тебя удачным и счастливым!\n\nМожешь забрать свой приз!",
        "answer": "конец",
        "type": "final",
        "hint": None
    }
]

# Функции создания клавиатур для разных состояний
def get_start_keyboard():
    """Клавиатура для начального состояния"""
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="🎮 Начать квест")]],
        resize_keyboard=True
    )

def get_game_keyboard():
    """Клавиатура во время игры"""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🔄 Начать заново")],
            [KeyboardButton(text="❓ Помощь")]
        ],
        resize_keyboard=True
    )

def get_fake_roulette_keyboard():
    """Клавиатура для фальшивой рулетки"""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🎰 Крутануть слот")],
            [KeyboardButton(text="❓ Помощь")],
            [KeyboardButton(text="🔄 Начать заново")]
        ],
        resize_keyboard=True
    )

def get_completed_keyboard():
    """Клавиатура после завершения игры"""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🎮 Пройти еще раз")],
            [KeyboardButton(text="🔄 Сбросить прогресс")]
        ],
        resize_keyboard=True
    )

def get_continue_keyboard():
    """Клавиатура для продолжения незавершенного квеста"""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="▶️ Продолжить")],
            [KeyboardButton(text="🔄 Начать заново")]
        ],
        resize_keyboard=True
    )

@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    user_id = message.from_user.id

    try:
        conn = sqlite3.connect('quest.db')
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        user = cursor.fetchone()

        if not user:
            cursor.execute("INSERT INTO users (user_id) VALUES (?)", (user_id,))
            conn.commit()
            cursor.execute("SELECT current_level, completed FROM users WHERE user_id = ?", (user_id,))
            row = cursor.fetchone()
            current_level, completed = row[0], row[1] if row else (0, 0)
        else:
            cursor.execute("SELECT current_level, completed FROM users WHERE user_id = ?", (user_id,))
            row = cursor.fetchone()
            current_level = row[0] if row else 0
            completed = row[1] if row else 0

        cursor.close()
        conn.close()

        if completed:
            await message.answer(
                "🎉 Ты уже прошел весь квест! Поздравляю!\n\n"
                "Хочешь пройти его еще раз?",
                reply_markup=get_completed_keyboard()
            )
            await state.set_state(UserStates.completed)
        elif current_level > 0:
            await message.answer(
                "🔄 Я вижу, у тебя есть незавершенный квест!\n"
                "Продолжить с последнего задания или начать заново?",
                reply_markup=get_continue_keyboard()
            )
            await state.set_state(UserStates.playing)
        else:
            await message.answer(
                "🎄Короче, Меченый, я тебя спас и в благородство играть не буду: выполнишь для меня пару заданий — и мы в расчёте🎄\n\n"
                "🎄Я пытался сделать игру максимально смешной и интересной, поэтому СЛЕДИ ЗА СЮЖЕТОМ, ЧИТАЙ И ИГРАЙ ВНИМАТЕЛЬНО!🎄\n\n"
                "🎄Самый быстрый и смышленный получит приз!🎄\n\n"
                "🎄Тебя ждет 10 увлекательных заданий, чтобы добраться до финального подарка.🎄\n\n"
                "🎄Готов проверить свои силы?🎄",
                reply_markup=get_start_keyboard()
            )
            await state.set_state(UserStates.waiting_start)
    except Exception as e:
        logger.error(f"❌ Ошибка в cmd_start: {e}")
        await message.answer("⚠️ Произошла ошибка при загрузке данных. Попробуйте позже.")

@dp.message(UserStates.waiting_start)
async def handle_waiting_start(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    text = message.text.lower().strip()

    if text == "🎮 начать квест":
        try:
            conn = sqlite3.connect('quest.db')
            cursor = conn.cursor()
            cursor.execute("UPDATE users SET current_level = 1 WHERE user_id = ?", (user_id,))
            conn.commit()
            conn.close()

            await message.answer("🎮 Квест начат! Вот первое задание:", reply_markup=get_game_keyboard())
            await send_question(message, state, 0)
            await state.set_state(UserStates.playing)
        except Exception as e:
            logger.error(f"❌ Ошибка в handle_waiting_start: {e}")
            await message.answer("⚠️ Произошла ошибка при запуске квеста. Попробуйте позже.")
    else:
        await message.answer(
            "Пожалуйста, нажмите кнопку '🎮 Начать квест' для начала игры",
            reply_markup=get_start_keyboard()
        )

@dp.message(UserStates.playing)
async def handle_playing(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    text = message.text.lower().strip()

    if text == "🔄 начать заново":
        reset_user_progress(user_id)
        await message.answer(
            "🔄 Квест начат заново!\n\n"
            "Все твои предыдущие ответы и подсказки сброшены.",
            reply_markup=get_start_keyboard()
        )
        await message.answer(
            "🎄Короче, Меченый, я тебя спас и в благородство играть не буду: выполнишь для меня пару заданий — и мы в расчёте🎄\n\n"
            "🎄Я пытался сделать игру максимально смешной и интересной, поэтому СЛЕДИ ЗА СЮЖЕТОМ, ЧИТАЙ И ИГРАЙ ВНИМАТЕЛЬНО!🎄\n\n"
            "🎄Самый быстрый и смышленный получит приз!🎄\n\n"
            "🎄Тебя ждет 10 увлекательных заданий, чтобы добраться до финального подарка.🎄\n\n"
            "🎄Готов проверить свои силы?🎄",
            reply_markup=get_start_keyboard()
        )
        await state.set_state(UserStates.waiting_start)
        return

    if text == "❓ помощь":
        await message.answer(
            "🎮 Правила игры:\n"
            "• Отвечай на вопросы по поряДку\n"
            "• если не знАешь ответ - используй подсказки\n"
            "• можно начать заново в любой момент\n\n"
            "🔄 Рестарт:\n"
            "кнОпКа '🔄 начать заново' сбросит твой прогресс\n\n",
            parse_mode=None
        )
        return

    if text == "▶️ продолжить":
        try:
            conn = sqlite3.connect('quest.db')
            cursor = conn.cursor()
            cursor.execute("SELECT current_level FROM users WHERE user_id = ?", (user_id,))
            row = cursor.fetchone()
            current_level = row[0] if row else 0
            conn.close()

            if current_level > 0 and current_level <= len(QUESTIONS):
                await send_question(message, state, current_level - 1)
            else:
                await message.answer("❌ Что-то пошло не так. Начни квест заново.", reply_markup=get_start_keyboard())
                await state.set_state(UserStates.waiting_start)
        except Exception as e:
            logger.error(f"❌ Ошибка в обработке продолжения: {e}")
            await message.answer("⚠️ Произошла ошибка. Попробуйте позже.", reply_markup=get_start_keyboard())
        return

    # Обработка ответа на задание
    try:
        conn = sqlite3.connect('quest.db')
        cursor = conn.cursor()
        cursor.execute("SELECT current_level, completed, hints_used FROM users WHERE user_id = ?", (user_id,))
        result = cursor.fetchone()
    except Exception as e:
        logger.error(f"❌ Ошибка при получении данных пользователя: {e}")
        await message.answer("⚠️ Произошла ошибка при загрузке данных. Попробуйте позже.")
        return

    if not result:
        await message.answer("Пожалуйста, начните с команды /start")
        return

    current_level = result[0] if result else 0
    completed = result[1] if result else 0
    hints_used = result[2] if result else None

    if completed:
        await message.answer(
            "🎉 Квест уже завершен! Поздравляю!",
            reply_markup=get_completed_keyboard()
        )
        await state.set_state(UserStates.completed)
        conn.close()
        return

    if current_level == 0:
        try:
            conn = sqlite3.connect('quest.db')
            cursor = conn.cursor()
            cursor.execute("UPDATE users SET current_level = 1 WHERE user_id = ?", (user_id,))
            conn.commit()
            conn.close()
            await message.answer("🎮 Начинаем квест!", reply_markup=get_game_keyboard())
            await send_question(message, state, 0)
            await state.set_state(UserStates.playing)
        except Exception as e:
            logger.error(f"❌ Ошибка при инициализации квеста: {e}")
            await message.answer("⚠️ Произошла ошибка. Попробуйте позже.")
        return

    if current_level - 1 >= len(QUESTIONS):
        await message.answer("❌ Квест завершен!", reply_markup=get_completed_keyboard())
        return

    current_question = QUESTIONS[current_level - 1]

    # Если текущее задание - фальшивая рулетка
    if current_question.get("type") == "fake_roulette":
        await send_question(message, state, current_level - 1)
        return

    correct_answer = current_question["answer"].lower().strip()

    hint_used_for_level = str(current_level) in (hints_used or "").split(',') if hints_used else False

    if text == correct_answer:
        next_level = current_level + 1

        if next_level > len(QUESTIONS):
            try:
                conn = sqlite3.connect('quest.db')
                cursor = conn.cursor()
                cursor.execute("UPDATE users SET completed = 1 WHERE user_id = ?", (user_id,))
                conn.commit()
                conn.close()
                print(f"🏆 Пользователь {user_id} завершил квест!")
                await message.answer(QUESTIONS[-1]["text"], reply_markup=get_completed_keyboard())
                await state.set_state(UserStates.completed)
            except Exception as e:
                logger.error(f"❌ Ошибка при завершении квеста: {e}")
                await message.answer("⚠️ Произошла ошибка при завершении квеста. Попробуйте позже.")
        else:
            try:
                conn = sqlite3.connect('quest.db')
                cursor = conn.cursor()
                cursor.execute("UPDATE users SET current_level = ? WHERE user_id = ?", (next_level, user_id))
                conn.commit()
                conn.close()
                print(f"✅ Пользователь {user_id} прошел уровень {current_level}, перешел на {next_level}")
                await send_question(message, state, current_level)
            except Exception as e:
                logger.error(f"❌ Ошибка при переходе на следующий уровень: {e}")
                await message.answer("⚠️ Произошла ошибка при переходе на следующий уровень. Попробуйте позже.")
    else:
        if current_question.get("hint") and not hint_used_for_level:
            new_hints_used = f"{current_level}" if not hints_used else f"{hints_used},{current_level}"
            try:
                conn = sqlite3.connect('quest.db')
                cursor = conn.cursor()
                cursor.execute("UPDATE users SET hints_used = ? WHERE user_id = ?", (new_hints_used, user_id))
                conn.commit()
                conn.close()
                print(f"💡 Пользователь {user_id} получил подсказку для уровня {current_level}")
                await message.answer("❌ Неправильно! Но у меня есть для тебя подсказка...")
                await send_question(message, state, current_level - 1, show_hint=True)
            except Exception as e:
                logger.error(f"❌ Ошибка при сохранении подсказки: {e}")
                await message.answer("⚠️ Произошла ошибка. Попробуйте позже.")
        else:
            if current_question.get("hint"):
                await message.answer(f"❌ Все еще не верно! Вспомни подсказку: {current_question['hint']}")
            else:
                await message.answer("❌ Неправильно! Попробуй еще раз или подумай внимательнее.")

    conn.close()

@dp.message(UserStates.fake_roulette)
async def handle_fake_roulette(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    text = message.text.lower().strip()

    # Получаем текущий уровень
    try:
        conn = sqlite3.connect('quest.db')
        cursor = conn.cursor()
        cursor.execute("SELECT current_level FROM users WHERE user_id = ?", (user_id,))
        row = cursor.fetchone()
        current_level = row[0] if row else 0
        conn.close()
    except Exception as e:
        logger.error(f"❌ Ошибка при получении уровня: {e}")
        await message.answer("⚠️ Произошла ошибка. Попробуйте позже.")
        return

    if text == "🔄 начать заново":
        reset_user_progress(user_id)
        await message.answer("🔄 Квест начат заново!", reply_markup=get_start_keyboard())
        await state.set_state(UserStates.waiting_start)
        return

    if text == "❓ помощь":
        current_question = QUESTIONS[current_level - 1]
        # Безопасный текст без HTML-тегов
        help_text = (
            "🎰 Правила слотов:\n"
            "• Эта рулетка создана казино специально для лохов\n"
            "• В нее невозможно выиграть, как и в реальном казино\n"
            "• Поэтому жирные уебан Дед Мороз проиграл всех оленей и теперь плачет\n\n"
            "💡 СЕКРЕТНЫЙ СПОСОБ ПРОЙТИ ЗАДАНИЕ:\n"
            "Напиши: 'пизда оленям'\n"
        )
        await message.answer(help_text, reply_markup=get_fake_roulette_keyboard())
        return

    # ИСПРАВЛЕНО: Проверяем правильный текст кнопки
    if text == "🎰 крутануть слот":
        # Отправляем рулетку для анимации
        await message.answer("🎲 Кручу слоты...", reply_markup=get_fake_roulette_keyboard())
        try:
            # Отправляем анимированную рулетку
            dice_msg = await message.answer_dice(emoji="🎰")

            # Через 3 секунды говорим, что проиграл
            await asyncio.sleep(3)
            await message.answer(
                "❌ Проигрыш!\n"
                "Лошара!",
                reply_markup=get_fake_roulette_keyboard()
            )
        except Exception as e:
            logger.error(f"❌ Ошибка при отправке рулетки: {e}")
            await message.answer("❌ Ошибка при отправке рулетки. Попробуй еще раз.",
                                 reply_markup=get_fake_roulette_keyboard())
        return

    # Проверяем секретный ответ
    current_question = QUESTIONS[current_level - 1]
    if text == current_question["answer"].lower().strip():
        # Переходим к следующему заданию
        try:
            conn = sqlite3.connect('quest.db')
            cursor = conn.cursor()
            next_level = current_level + 1

            cursor.execute("UPDATE users SET current_level = ? WHERE user_id = ?", (next_level, user_id))
            conn.commit()
            conn.close()

            await message.answer("🎉 УРА! Ты победил казино!\nНо олени уже в паштете!",
                                 reply_markup=get_game_keyboard())
            await send_question(message, state, current_level)
            await state.set_state(UserStates.playing)
        except Exception as e:
            logger.error(f"❌ Ошибка при переходе после рулетки: {e}")
            await message.answer("⚠️ Произошла ошибка. Попробуйте позже.")
        return

    # Любое другое сообщение
    await message.answer(
        "🎰 Пожалуйста, используй кнопки ниже!\n"
        "Казино не принимает такие ставки! 😈",
        reply_markup=get_fake_roulette_keyboard()
    )

@dp.message(UserStates.completed)
async def handle_completed(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    text = message.text.lower().strip()

    if text == "🎮 пройти еще раз" or text == "🔄 сбросить прогресс":
        reset_user_progress(user_id)
        await message.answer(
            "🔄 Квест начат заново!\n\n"
            "Все твои предыдущие ответы и подсказки сброшены.",
            reply_markup=get_start_keyboard()
        )
        await message.answer(
            "🎄Короче, Меченый, я тебя спас и в благородство играть не буду: выполнишь для меня пару заданий — и мы в расчёте🎄\n\n"
            "🎄Я пытался сделать игру максимально смешной и интересной, поэтому СЛЕДИ ЗА СЮЖЕТОМ, ЧИТАЙ И ИГРАЙ ВНИМАТЕЛЬНО!🎄\n\n"
            "🎄Самый быстрый и смышленный получит приз!🎄\n\n"
            "🎄Тебя ждет 10 увлекательных заданий, чтобы добраться до финального подарка.🎄\n\n"
            "🎄Готов проверить свои силы?🎄",
            reply_markup=get_start_keyboard()
        )
        await state.set_state(UserStates.waiting_start)
    else:
        await message.answer(
            "Выбери действие:",
            reply_markup=get_completed_keyboard()
        )

async def send_question(message: types.Message, state: FSMContext, level_index: int, show_hint=False):
    question = QUESTIONS[level_index]

    if show_hint and question.get("hint"):
        await message.answer(f"{question['hint']}\n\nПопробуй еще раз:", reply_markup=get_game_keyboard())
        return

    # Для фальшивой рулетки
    if question.get("type") == "fake_roulette":
        await message.answer(question['text'], reply_markup=get_fake_roulette_keyboard())
        await state.set_state(UserStates.fake_roulette)
        return

    # Для финала
    if question["type"] == "final":
        await message.answer(question['text'], reply_markup=get_completed_keyboard())
        return

    # Для обычных заданий
    await message.answer(f"{question['text']}\n\nНапиши ответ:", reply_markup=get_game_keyboard())

    # Отправляем фото с эффектом спойлера
    if question.get("type") == "spoiler_photo" and question.get("photo"):
        photo_path = question["photo"]
        if os.path.exists(photo_path):
            photo = FSInputFile(photo_path)
            await message.answer_photo(photo, caption="📸 Фото с места событий", has_spoiler=True)
        else:
            await message.answer(f"⚠️ Фото '{photo_path}' не найдено.")

    # Отправляем аудио если есть
    elif question.get("type") == "audio" and question.get("audio"):
        audio_path = question["audio"]
        if os.path.exists(audio_path):
            audio = FSInputFile(audio_path)
            await message.answer_audio(audio, caption="🎧 Аудиосообщение от Деда Мороза")
        else:
            await message.answer(f"⚠️ Аудиофайл '{audio_path}' не найден.")

# Главная функция
async def main():
    try:
        init_db()
        print("✅ Бот успешно запущен!")
        print("🔄 Ожидание сообщений от пользователей...")
        print("📁 Проверьте наличие файлов:")
        print(f"   - Аудио: 'Дорогие детишки.mp3'")
        print(f"   - Фото: 'yahroma.jpg', 'rebus.jpg', 'maze.jpg', 'elf.jpg', 'pop.jpg'")
        await dp.start_polling(bot)
    except Exception as e:
        logger.error(f"❌ Фатальная ошибка: {e}")
        print(f"❌ Фатальная ошибка: {e}")

if __name__ == "__main__":
    asyncio.run(main())
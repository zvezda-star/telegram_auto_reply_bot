import os
import re
import json
import random
import asyncio
from datetime import datetime
from difflib import SequenceMatcher

from telethon import TelegramClient, events
from dotenv import load_dotenv

load_dotenv()

API_ID = os.getenv("API_ID")
API_HASH = os.getenv("API_HASH")

if not API_ID or not API_HASH:
    print("Ошибка: не найдены API_ID и API_HASH в файле .env")
    exit(1)

API_ID = int(API_ID)
SESSION_NAME = "alex_session"

MIN_DELAY = 3
MAX_DELAY = 5
SIMILARITY_THRESHOLD = 0.7

DEFAULT_RESPONSE = "С тобой разговаривает бот. _Имя_ сейчас занят, он сам тебе ответит позже"

IGNORE_WORDS = ["пока", "до свидания", "спокойной ночи", "удачи"]

GREETINGS = {
    "привет": ["Привет"],
    "здравствуйте": ["Здравствуйте"],
    "здорово": ["Здорово"],
    "здарова": ["Здарова"],
    "доброе утро": ["Доброе утро"],
    "добрый день": ["Добрый день"],
    "добрый вечер": ["Добрый вечер"],
}

QUESTIONS = {
    "как дела": ["нормально, сам как", "отлично, а у тебя", "нормально, как сам", "отлично"],
    "как ты": ["нормально", "отлично"],
    "что делаешь": ["работаю", "отдыхаю", "программирую", "сижу за компом"],
    "где ты": ["дома", "в школе", "на улице"],
}

THANKS = {
    "спасибо": ["не за что"],
    "благодарю": ["пожалуйста"],
}

CONGRATULATIONS = {
    "с днём рождения": ["спасибо"],
    "с новым годом": ["спасибо, и тебя с новым годом"],
    "с праздником": ["спасибо, и тебя с праздником"],
    "поздравляю": ["спасибо"],
}

def similar(a, b):
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()

def find_best_match(text, patterns_dict, threshold=SIMILARITY_THRESHOLD):
    text_lower = text.lower()
    for key in patterns_dict.keys():
        if key in text_lower:
            return key, patterns_dict[key]
    best_key = None
    best_score = 0
    for key in patterns_dict.keys():
        score = similar(text_lower, key)
        if score > best_score and score >= threshold:
            best_score = score
            best_key = key
    if best_key:
        return best_key, patterns_dict[best_key]
    return None, None

def extract_greeting(text):
    text_lower = text.lower().strip()
    for greet in GREETINGS.keys():
        if text_lower.startswith(greet) or text_lower.startswith(greet + ",") or text_lower.startswith(greet + " "):
            return greet
    return None

def remove_greeting(text, greeting):
    text_lower = text.lower()
    if text_lower.startswith(greeting):
        rest = text[len(greeting):].strip()
        rest = re.sub(r'^[,.\s]+', '', rest)
        return rest
    return text

def should_ignore(text):
    text_lower = text.lower().strip()
    for word in IGNORE_WORDS:
        if word == text_lower or text_lower.startswith(word):
            return True
    return False

def get_greeting_response(greeting_word):
    if greeting_word in GREETINGS:
        return random.choice(GREETINGS[greeting_word])
    return None

def get_response_for_question(text):
    key, responses = find_best_match(text, QUESTIONS)
    if key:
        return random.choice(responses)
    return None

def get_response_for_thanks(text):
    key, responses = find_best_match(text, THANKS)
    if key:
        return random.choice(responses)
    return None

def get_response_for_congrats(text):
    key, responses = find_best_match(text, CONGRATULATIONS)
    if key:
        return random.choice(responses)
    return None

def log_response(user_id, user_name, user_message, bot_response, response_type):
    log_entry = {
        "timestamp": datetime.now().isoformat(),
        "user_id": user_id,
        "user_name": user_name,
        "user_message": user_message,
        "bot_response": bot_response,
        "response_type": response_type
    }
    try:
        if os.path.exists("logs.json"):
            with open("logs.json", "r", encoding="utf-8") as f:
                logs = json.load(f)
        else:
            logs = []
        logs.append(log_entry)
        with open("logs.json", "w", encoding="utf-8") as f:
            json.dump(logs, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

async def main():
    client = TelegramClient(SESSION_NAME, API_ID, API_HASH)
    await client.start()
    print("Бот запущен. Слушаю личные сообщения.")

    me = await client.get_me()
    my_username = me.username

    @client.on(events.NewMessage(incoming=True))
    async def handle_message(event):
        if not event.is_private:
            return
        message = event.message
        sender = await event.get_sender()
        if sender.is_self:
            return
        text = message.raw_text
        if not text:
            return
        user_id = sender.id
        user_name = sender.first_name or "Пользователь"

        if should_ignore(text):
            return

        delay = random.uniform(MIN_DELAY, MAX_DELAY)
        await asyncio.sleep(delay)

        greeting_word = extract_greeting(text)
        greeting_response = None
        rest_text = text

        if greeting_word:
            greeting_response = get_greeting_response(greeting_word)
            rest_text = remove_greeting(text, greeting_word)

        if greeting_response:
            await message.reply(greeting_response)
            log_response(user_id, user_name, text, greeting_response, "greeting")
            await client.send_message(my_username, f"Ответил {user_name} на приветствие: {greeting_response}")
            if not rest_text:
                return

        if rest_text:
            congrats_response = get_response_for_congrats(rest_text)
            if congrats_response:
                await asyncio.sleep(1)
                await message.reply(congrats_response)
                log_response(user_id, user_name, text, congrats_response, "congrats")
                await client.send_message(my_username, f"Ответил {user_name} на поздравление: {congrats_response}")
                return

            thanks_response = get_response_for_thanks(rest_text)
            if thanks_response:
                await asyncio.sleep(1)
                await message.reply(thanks_response)
                log_response(user_id, user_name, text, thanks_response, "thanks")
                await client.send_message(my_username, f"Ответил {user_name} на благодарность: {thanks_response}")
                return

            question_response = get_response_for_question(rest_text)
            if question_response:
                await asyncio.sleep(1)
                await message.reply(question_response)
                log_response(user_id, user_name, text, question_response, "question")
                await client.send_message(my_username, f"Ответил {user_name} на вопрос: {question_response}")
                return

            if greeting_response:
                await asyncio.sleep(1)
                await message.reply(DEFAULT_RESPONSE)
                log_response(user_id, user_name, text, DEFAULT_RESPONSE, "default")
                await client.send_message(my_username, f"Ответил {user_name} дефолтным сообщением")
            else:
                await message.reply(DEFAULT_RESPONSE)
                log_response(user_id, user_name, text, DEFAULT_RESPONSE, "default")
                await client.send_message(my_username, f"Ответил {user_name} дефолтным сообщением")

    await client.run_until_disconnected()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Бот остановлен")
#регистрация и вход, юзеры в users.txt шифром виженера
import string

import data

USERS = data.ROOT / "users.txt"
ALPHABET = string.digits + string.ascii_letters + "абвгдеёжзийклмнопрстуфхцчшщъыьэюяАБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ"
KEY = "Birzha2025"


def shift(text, key, sign):
    #сдвиг символа на букву ключа, sign 1 вперед -1 назад
    out = []
    for i, ch in enumerate(text):
        k = ALPHABET.index(key[i % len(key)])
        out.append(ALPHABET[(ALPHABET.index(ch) + sign * k) % len(ALPHABET)])
    return "".join(out)


def encrypt(text, key=KEY):
    return shift(text, key, 1)


def decrypt(text, key=KEY):
    return shift(text, key, -1)


def check(login, password):
    #ошибка или none
    if not login or not password:
        return "Введите логин и пароль"
    if not 3 <= len(login) <= 20:
        return "Логин: от 3 до 20 символов"
    if len(password) < 6:
        return "Пароль: не меньше 6 символов"
    if any(ch not in ALPHABET for ch in login + password):
        return "Логин и пароль: только русские и латинские буквы и цифры"
    return None


def read_users():
    #логин -> пароль из файла
    users = {}
    if USERS.exists():
        for line in USERS.read_text(encoding="utf-8-sig").splitlines():  #sig: блокнот пишет bom
            if line.strip():
                try:
                    login, password = line.split()
                    users[decrypt(login)] = decrypt(password)
                except ValueError:  #не две части или чужой символ
                    raise ValueError(f"Файл {USERS.name} испорчен, строка: {line}")
    return users


def register(login, password):
    #(успех, сообщение)
    error = check(login, password)
    if error:
        return False, error
    if login in read_users():
        return False, "Такой логин уже есть, нажмите «Назад ко входу»"
    with open(USERS, "a", encoding="utf-8") as f:
        f.write(f"{encrypt(login)} {encrypt(password)}\n")
    return True, f"Вы зарегистрировались, {login}"


def sign_in(login, password):
    #(успех, сообщение)
    if not login or not password:
        return False, "Введите логин и пароль"
    users = read_users()
    if login not in users:
        return False, "Нет такого пользователя, нажмите «Зарегистрироваться»"
    if users[login] != password:
        return False, "Неверный пароль"
    return True, f"Вы вошли, {login}"

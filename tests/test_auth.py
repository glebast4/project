import sys
import tkinter as tk
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
import auth
import gui


@pytest.fixture
def users(monkeypatch, tmp_path):
    path = tmp_path / "users.txt"
    monkeypatch.setattr(auth, "USERS", path)
    return path


def test_encrypt_decrypt():
    for text in ["TestTest", "12345678", "Иван2025", "zZ9аЯ"]:
        secret = auth.encrypt(text)
        assert secret != text and len(secret) == len(text)
        assert auth.decrypt(secret) == text
    assert len(set(auth.encrypt("aaaa"))) > 1  #одна буква шифруется по разному


def test_check_like_methodology():
    assert auth.check("TestTest", "12345678") is None
    assert auth.check("Te1235st36Test", "12345678") is None
    assert auth.check("", "12345678") == "Введите логин и пароль"
    assert auth.check("T", "12345678") == "Логин: от 3 до 20 символов"
    assert auth.check("TestTest", "123") == "Пароль: не меньше 6 символов"
    assert auth.check("Test Test", "12345678") == "Логин и пароль: только русские и латинские буквы и цифры"


def test_register_then_sign_in(users):
    assert auth.register("TestTest", "12345678")[0]
    text = users.read_text(encoding="utf-8")
    assert "TestTest" not in text and "12345678" not in text
    assert auth.register("TestTest", "87654321") == (False, "Такой логин уже есть, нажмите «Назад ко входу»")
    assert auth.sign_in("TestTest", "12345678") == (True, "Вы вошли, TestTest")
    assert auth.sign_in("TestTest", "00000000") == (False, "Неверный пароль")
    assert auth.sign_in("Nobody", "12345678")[1].startswith("Нет такого пользователя")
    assert auth.sign_in("", "") == (False, "Введите логин и пароль")
    users.write_text(users.read_text(encoding="utf-8"), encoding="utf-8-sig")
    assert auth.sign_in("TestTest", "12345678")[0]  #bom от блокнота не мешает
    for bad in ["сломанная строка тут\n", "admin pa$$word\n"]:
        users.write_text(bad, encoding="utf-8")
        with pytest.raises(ValueError, match="испорчен"):
            auth.sign_in("TestTest", "12345678")


def test_login_window_opens_app(users):
    try:
        root = gui.ctk.CTk()
    except tk.TclError:
        pytest.skip("нет экрана для окна")
    root.withdraw()
    opened = []
    try:
        win = gui.LoginWindow(root, opened.append)
        assert win.title.cget("text") == "Вход в программу"
        win.other_btn.invoke()  #на регистрацию
        assert win.title.cget("text") == "Регистрация"
        assert win.main_btn.cget("text") == "Зарегистрироваться"
        win.login.insert(0, "TestTest")
        win.password.insert(0, "123")
        win.main_btn.invoke()
        assert win.message.cget("text") == "Пароль: не меньше 6 символов" and opened == []
        win.other_btn.invoke()  #назад
        assert win.title.cget("text") == "Вход в программу" and win.message.cget("text") == ""
        assert win.password.get() == ""  #пароль стерся
        win.other_btn.invoke()
        win.password.insert(0, "12345678")
        root.event_generate("<Return>")  #enter регистрирует
        root.update()
        assert opened == ["TestTest"]
        win = gui.LoginWindow(root, opened.append)
        win.login.insert(0, "TestTest")
        win.password.insert(0, "12345678")
        root.event_generate("<Return>")  #enter входит
        root.update()
        assert opened == ["TestTest", "TestTest"]
    finally:
        root.destroy()

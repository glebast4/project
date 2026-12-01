import sys
import time
import tkinter as tk
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
import gui


def candles(closes):
    idx = pd.date_range("2024-01-01", periods=len(closes), freq="D", name="Date")
    c = pd.Series(closes, index=idx, dtype=float)
    return pd.DataFrame({"Open": c, "High": c, "Low": c, "Close": c, "Volume": 1000.0})


def pump(root, until, seconds=60):
    end = time.time() + seconds
    while not until() and time.time() < end:
        root.update()
        time.sleep(0.01)
    assert until(), "окно не дошло до нужного состояния"


def semi_stopped_on_signal(monkeypatch):
    #полуавто, бот ждет на первом buy
    prices = list(range(60, 30, -1)) + list(range(30, 90)) + list(range(90, 40, -1))
    monkeypatch.setattr(gui.data, "load", lambda ticker: candles(prices))
    errors = []
    monkeypatch.setattr(gui.messagebox, "showerror", lambda *a, **k: errors.append(a))
    try:
        root = gui.ctk.CTk()
    except tk.TclError:
        pytest.skip("нет экрана для окна")
    root.withdraw()
    app = gui.App(root)
    pump(root, lambda: app.df is not None)
    app.mode.set("Полуавто")
    app._on_mode("Полуавто")
    app.delay.set(20)
    app.start()
    pump(root, lambda: not app.running)
    return root, app, errors


def test_mode_switch_cancels_auto_resume(monkeypatch):
    root, app, errors = semi_stopped_on_signal(monkeypatch)
    try:
        assert app.waiting
        app.mode.set("Авто")
        app._on_mode("Авто")
        app.manual("buy")
        assert app.acc.shares > 0 and not app.running  #в авто дальше не едет
        assert errors == []
    finally:
        root.destroy()


def test_semi_auto_pauses_and_manual_orders(monkeypatch):
    root, app, errors = semi_stopped_on_signal(monkeypatch)
    try:
        first_buy = int(app.df["Signal"].tolist().index(1))
        assert app.i == first_buy
        assert app.signal_label.cget("text") == "BUY"
        assert app.acc.trades == []
        assert app.status.cget("text").startswith("Бот предлагает сделку")
        assert app.start_btn.cget("text") == "Продолжить"

        app.manual("buy")  #сделал как бот сказал, едет дальше
        assert app.acc.shares > 0 and app.acc.trades[-1]["Кто"] == "Вы"
        assert app.running and app.i == first_buy + 1
        assert app.start_btn.cget("text") == "Старт"
        app.pause()
        assert app.start_btn.cget("text") == "Продолжить"
        app.manual("buy")
        assert app.status.cget("text") == "Позиция уже открыта: покупка идёт на все деньги"
        assert not app.running  #без сигнала не едет
        app.step()
        app.manual("sell")
        assert app.acc.shares == 0 and len(app.acc.trades) == 2
        app.manual("sell")
        assert app.status.cget("text") == "Нет акций для продажи"

        assert errors == []
    finally:
        root.destroy()


def test_semi_signal_on_current_bar_and_end(monkeypatch):
    monkeypatch.setattr(gui.data, "load", lambda ticker: candles(range(100, 200)))
    errors = []
    monkeypatch.setattr(gui.messagebox, "showerror", lambda *a, **k: errors.append(a))
    try:
        root = gui.ctk.CTk()
    except tk.TclError:
        pytest.skip("нет экрана для окна")
    root.withdraw()
    try:
        app = gui.App(root)
        pump(root, lambda: app.df is not None)
        app.mode.set("Полуавто")
        app._on_mode("Полуавто")
        app._on_strategy("Купил и держи")
        app.start()
        assert app.waiting and app.i == 0 and not app.running  #buy на первой свече не проскочил
        app.manual("buy")
        app.pause()
        assert app.acc.shares > 0
        while app.step():
            pass
        app.manual("buy")
        assert app.status.cget("text") == "История закончилась, сделки больше не принимаются"
        assert app.acc.shares == 0 and errors == []
    finally:
        root.destroy()


def test_apply_button_next_to_strategy_and_tooltip(monkeypatch):
    monkeypatch.setattr(gui.data, "load", lambda ticker: candles(range(100, 200)))
    errors = []
    monkeypatch.setattr(gui.messagebox, "showerror", lambda *a, **k: errors.append(a))
    try:
        root = gui.ctk.CTk()
    except tk.TclError:
        pytest.skip("нет экрана для окна")
    root.geometry("1500x900")
    try:
        app = gui.App(root)
        pump(root, lambda: app.df is not None)
        app._on_strategy("Купил и держи")
        pump(root, lambda: app.df is not None and app.strategy == "Купил и держи")
        root.update()
        gap = app.apply_btn.winfo_x() - (app.strategy_btn.winfo_x() + app.strategy_btn.winfo_width())
        assert not app.params_frame.winfo_ismapped() and gap < 20

        app._on_strategy("MACD")
        pump(root, lambda: "MACD" in app.df)
        app.step()
        root.update()  #поля появляются только после update
        assert app.params_frame.winfo_ismapped() and len(app.param_vars) == 3
        assert app.params_frame.winfo_x() < app.apply_btn.winfo_x()

        tip = gui.Tooltip(app.apply_btn, lambda: gui.ABOUT[app.strategy])
        tip._show()
        assert "MACD" in tip.tip.winfo_children()[0].cget("text")
        tip._hide()
        assert tip.tip is None
        assert errors == []
    finally:
        root.destroy()


def test_missing_file_keeps_current_ticker(monkeypatch, tmp_path):
    def fake_load(ticker):
        if ticker == "GAZP":
            raise ValueError("Нет файла с ценами GAZP: положите GAZP.csv в папку data")
        return candles(range(100, 200))
    monkeypatch.setattr(gui.data, "load", fake_load)
    monkeypatch.setattr(gui.data, "DATA_DIR", tmp_path)  #плитки не читают настоящие файлы
    errors = []
    monkeypatch.setattr(gui.messagebox, "showerror", lambda *a, **k: errors.append(a))
    try:
        root = gui.ctk.CTk()
    except tk.TclError:
        pytest.skip("нет экрана для окна")
    root.withdraw()
    try:
        app = gui.App(root)
        pump(root, lambda: app.df is not None)
        before = app.df
        app.select_ticker("GAZP")
        assert errors and "положите GAZP.csv" in errors[0][1]
        assert app.ticker == "SBER" and app.df is before  #акция и цены прежние
        assert app.cards["SBER"][0].cget("border_color") == app.c["accent"]
    finally:
        root.destroy()

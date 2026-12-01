import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk

import customtkinter as ctk
import matplotlib
matplotlib.use("Agg")  #с TkAgg pyplot заводит второй tk и сравнение падает
import matplotlib.pyplot as plt
import mplfinance as mpf
import numpy as np
import pandas as pd
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.ticker import FuncFormatter

import auth
import backtest
import data
import strategies

THEMES = {
    "Тёмная": {
        "bg": "#1E1F22", "panel": "#2B2D31", "panel2": "#383A40", "border": "#4E5058",
        "text": "#E3E5E8", "muted": "#9AA0A8", "accent": "#5B8DEF",
        "green": "#26A69A", "red": "#EF5350", "grid": "#34363C",
    },
    "Светлая": {
        "bg": "#EEF0F3", "panel": "#FFFFFF", "panel2": "#E4E7EB", "border": "#C5CAD1",
        "text": "#1F2328", "muted": "#66707A", "accent": "#2F6FDE",
        "green": "#089981", "red": "#E53935", "grid": "#ECEEF1",
    },
}
NAMES = {
    "SBER": "Сбербанк", "GAZP": "Газпром", "LKOH": "Лукойл", "ROSN": "Роснефть",
    "GMKN": "Норникель", "NVTK": "Новатэк", "VTBR": "ВТБ", "MGNT": "Магнит",
    "YDEX": "Яндекс", "MOEX": "Мосбиржа", "AAPL": "Apple", "MSFT": "Microsoft",
}
PARAM_LABELS = {"fast": "быстрая", "slow": "медленная", "period": "период",
                "low": "купить <", "high": "продать >", "width": "ширина σ",
                "signal": "сигнальная", "entry": "вход, дн", "exit": "выход, дн",
                "lookback": "окно, дн", "every": "пересмотр, дн"}
ABOUT = {
    "Пересечение SMA": "Покупка, когда быстрая средняя цена пересекает медленную снизу вверх, "
                       "продажа, когда сверху вниз.",
    "RSI": "Индекс относительной силы от 0 до 100. Покупка, когда RSI ниже нижнего уровня "
           "(акция перепродана), продажа выше верхнего.",
    "Полосы Боллинджера": "Покупка, когда цена падает ниже нижней полосы, продажа, когда "
                          "возвращается выше средней линии.",
    "MACD": "Разница быстрой и медленной экспоненциальных средних. Покупка, когда MACD "
            "пересекает свою сигнальную линию снизу вверх, продажа, когда сверху вниз.",
    "Стохастик": "Где цена закрытия внутри диапазона последних дней: 0 у минимума, 100 у "
                 "максимума. Покупка ниже нижнего уровня, продажа выше верхнего.",
    "Пробой канала": "Покупка, когда цена выше максимума прошлых дней (окно входа), продажа, "
                     "когда ниже минимума (окно выхода).",
    "Купил и держи": "Покупка в первый день и продажа в последний. С ней сравниваются "
                     "остальные стратегии.",
    "Адаптивная": "Бот сам выбирает стратегию по доходу за последние дни.",
}
PARAM_HINTS = {
    "fast": "Число дней в быстрой средней. Чем меньше дней, тем быстрее средняя реагирует на цену.",
    "slow": "Число дней в медленной средней, должно быть больше, чем в быстрой.",
    "period": "За сколько последних дней считается индикатор.",
    "low": "Ниже этого уровня индикатор даёт сигнал на покупку.",
    "high": "Выше этого уровня индикатор даёт сигнал на продажу.",
    "width": "Ширина полос в стандартных отклонениях цены. Чем шире полосы, тем реже сигналы.",
    "signal": "Число дней в средней от самой MACD (сигнальная линия).",
    "entry": "Покупка, когда цена выше максимума за столько прошлых дней.",
    "exit": "Продажа, когда цена ниже минимума за столько прошлых дней.",
    "lookback": "За сколько последних дней бот сравнивает доход стратегий.",
    "every": "Как часто бот заново выбирает стратегию.",
}
MODE_HINTS = {
    "Авто": "Бот сам покупает и продаёт по сигналам стратегии.",
    "Полуавто": "Бот останавливается на каждом сигнале, решение принимаете вы.",
    "Адаптивный": "Бот сам выбирает, по какой стратегии торговать.",
}
INFO_HINTS = {
    "Деньги": "Свободные деньги на счёте. В начале 100 000.",
    "Акции": "Сколько акций сейчас на счёте.",
    "Позиция": "Цена покупки и сколько процентов позиция принесла на текущий день.",
    "Капитал": "Деньги плюс акции по текущей цене.",
    "Доход": "Насколько капитал вырос или упал с начала, в процентах.",
    "Купил и держи": "Доход, если купить в первый день и ничего не делать. Для сравнения.",
    "Макс. просадка": "Самое большое падение капитала от предыдущего максимума.",
    "Сделок": "Сколько закрытых сделок (покупка и потом продажа).",
}
INDICATORS = ["RSI", "Стохастик", "MACD", "Сигнальная"]
SERVICE = set(data.COLUMNS) | {"Signal", "Выбор"} | set(INDICATORS)
MODES = ["Авто", "Полуавто", "Адаптивный"]
LINE_COLORS = ["#E0A030", "#9C7FE0", "#4FA3D9"]
FONT = "Segoe UI"

#график под темы
def chart_style(c):
    colors = mpf.make_marketcolors(up=c["green"], down=c["red"], edge="inherit", wick="inherit",
                                   volume={"up": c["green"], "down": c["red"]}, alpha=0.9)
    return mpf.make_mpf_style(
        base_mpf_style="charles", marketcolors=colors, facecolor=c["panel"], figcolor=c["panel"],
        edgecolor=c["border"], gridcolor=c["grid"], gridstyle="-", y_on_right=True,
        rc={"axes.labelcolor": c["muted"], "xtick.color": c["muted"], "ytick.color": c["muted"],
            "font.size": 8, "font.weight": "normal", "axes.edgecolor": c["border"],
            "font.family": FONT})

#подсказки
class Tooltip:
    def __init__(self, widget, text):
        self.widget, self.text = widget, text  #строка или ф-ия без арг
        self.tip = None
        self.job = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Motion>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")

    def _schedule(self, _event=None):
        self._hide()
        self.job = self.widget.after(500, self._show)

    def _show(self):
        self.job = None
        text = self.text() if callable(self.text) else self.text
        if not text or not self.widget.winfo_exists():
            return
        x = self.widget.winfo_pointerx() + 12
        y = self.widget.winfo_pointery() + 18
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        tk.Label(self.tip, text=text, justify="left", wraplength=300, bg="#FFFFE0", fg="#1F2328",
                 relief="solid", borderwidth=1, padx=6, pady=3, font=(FONT, 9)).pack()
        self.tip.update_idletasks()
        x = min(x, self.tip.winfo_screenwidth() - self.tip.winfo_reqwidth() - 4)
        y = min(y, self.tip.winfo_screenheight() - self.tip.winfo_reqheight() - 40)
        self.tip.wm_geometry(f"+{x}+{y}")

    def _hide(self, _event=None):
        if self.job:
            self.widget.after_cancel(self.job)
            self.job = None
        if self.tip:
            self.tip.destroy()
            self.tip = None


def money(v):
    return f"{v:,.2f}".replace(",", " ")

#окно входа
class LoginWindow:
    def __init__(self, root, on_done):
        c = THEMES["Тёмная"]
        ctk.set_appearance_mode("dark")
        root.configure(fg_color=c["bg"])
        self.on_done = on_done
        self.box = ctk.CTkFrame(root, fg_color=c["panel"], corner_radius=6, border_width=1,
                                border_color=c["border"])
        self.box.place(relx=0.5, rely=0.5, anchor="center")
        font = ctk.CTkFont(FONT, 13)
        self.title = ctk.CTkLabel(self.box, text="", font=ctk.CTkFont(FONT, 18, "bold"),
                                  text_color=c["text"])
        self.title.pack(padx=40, pady=(24, 4))
        self.hint = ctk.CTkLabel(self.box, text="", font=ctk.CTkFont(FONT, 11),
                                 text_color=c["muted"], wraplength=300)
        self.hint.pack(padx=40, pady=(0, 14))
        self.login = ctk.CTkEntry(self.box, placeholder_text="логин", width=300, height=34,
                                  font=font)
        self.login.pack(padx=40, pady=4)
        self.password = ctk.CTkEntry(self.box, placeholder_text="пароль", show="*", width=300,
                                     height=34, font=font)
        self.password.pack(padx=40, pady=4)
        row = ctk.CTkFrame(self.box, fg_color="transparent")
        row.pack(padx=40, pady=(12, 4))
        self.main_btn = ctk.CTkButton(row, width=145, height=34, font=font, fg_color=c["accent"])
        self.main_btn.pack(side="left", padx=(0, 10))
        self.other_btn = ctk.CTkButton(row, width=145, height=34, font=font, fg_color=c["panel2"],
                                       hover_color=c["border"], text_color=c["text"])
        self.other_btn.pack(side="left")
        #сообщения внизу как в методичке
        self.message = ctk.CTkLabel(self.box, text="", font=ctk.CTkFont(FONT, 12),
                                    text_color=c["red"], wraplength=300)
        self.message.pack(padx=40, pady=(6, 20))
        root.bind("<Return>", lambda e: self.main_btn.invoke())  #enter жмет главную кнопку
        self.set_mode(False)
        self.login.focus()

    def set_mode(self, registering):
        #вход или регистрация
        self.message.configure(text="")
        self.password.delete(0, "end")  #пароль не переносим
        self.box.master.title("Биржевой робот: регистрация" if registering else "Биржевой робот: вход")
        if registering:
            self.title.configure(text="Регистрация")
            self.hint.configure(text="Придумайте логин от 3 до 20 символов и пароль не короче 6. "
                                     "Только русские и латинские буквы и цифры.")
            self.main_btn.configure(text="Зарегистрироваться", command=self.register)
            self.other_btn.configure(text="Назад ко входу", command=lambda: self.set_mode(False))
        else:
            self.title.configure(text="Вход в программу")
            self.hint.configure(text="Введите логин и пароль. Нет аккаунта? Нажмите "
                                     "«Зарегистрироваться».")
            self.main_btn.configure(text="Войти", command=self.sign_in)
            self.other_btn.configure(text="Зарегистрироваться", command=lambda: self.set_mode(True))

    def sign_in(self):
        self._finish(*auth.sign_in(self.login.get().strip(), self.password.get()))

    def register(self):
        self._finish(*auth.register(self.login.get().strip(), self.password.get()))

    def _finish(self, ok, text):
        self.message.configure(text=text)
        if ok:
            user = self.login.get().strip()
            self.box.master.unbind("<Return>")
            self.box.destroy()
            self.on_done(user)


class App:
    def __init__(self, root, user=None):
        self.root = root
        root.title(f"Биржевой робот ({user})" if user else "Биржевой робот")
        root.report_callback_exception = lambda *exc: self._error(exc[1])

        self.theme = "Тёмная"
        self.c = THEMES[self.theme]
        self.ticker = data.TICKERS[0]
        self.strategy = "Пересечение SMA"
        self.prev_strategy = self.strategy  #куда вернуться после адаптивного
        self.params = dict(strategies.STRATEGIES[self.strategy][1])
        self.param_text = {}
        self.mode_value = "Авто"
        self.delay_value = 200
        self.window = 60  #свечей на графике
        self.df = None  #свечи с сигналами
        self.acc = None  #счет
        self.i = 0  #текущая свеча
        self.equity = []  #капитал по свечам
        self.last_table = None  #последнее сравнение
        self.status_text = ""
        self.running = False
        self.waiting = False  #полуавто ждет решения на сигнале
        self.job = None
        self.jobs = queue.Queue()

        self._build()
        self._update_cards()  #плитки считаем один раз
        self.root.after(100, self._poll)
        self.root.after(200, self.load)

    #interface
    def label(self, master, text="", size=12, color=None, bold=False, **kw):
        font = ctk.CTkFont(FONT, size, "bold" if bold else "normal")
        return ctk.CTkLabel(master, text=text, text_color=color or self.c["text"], font=font, **kw)

    def button(self, master, text, command, width=90, color=None, text_color=None):
        return ctk.CTkButton(master, text=text, command=command, width=width, height=30,
                             corner_radius=4, fg_color=color or self.c["panel2"],
                             hover_color=self.c["border"], text_color=text_color or self.c["text"],
                             font=ctk.CTkFont(FONT, 12))

    def frame(self, master):
        return ctk.CTkFrame(master, fg_color=self.c["panel"], corner_radius=6,
                            border_width=1, border_color=self.c["border"])

    def _build(self):
        c = self.c
        ctk.set_appearance_mode("dark" if self.theme == "Тёмная" else "light")
        self.root.configure(fg_color=c["bg"])
        self.root.grid_columnconfigure(1, weight=1)
        self.root.grid_rowconfigure(1, weight=1)

        self._build_header().grid(row=0, column=0, columnspan=3, sticky="ew", padx=6, pady=(6, 3))
        self._build_markets().grid(row=1, column=0, rowspan=2, sticky="ns", padx=(6, 3), pady=3)
        self._build_chart().grid(row=1, column=1, sticky="nsew", padx=3, pady=3)
        self._build_order().grid(row=1, column=2, rowspan=2, sticky="ns", padx=(3, 6), pady=3)
        self._build_bottom().grid(row=2, column=1, sticky="nsew", padx=3, pady=3)

        self.status = self.label(self.root, self.status_text, 11, c["muted"], anchor="w")
        self.status.grid(row=3, column=0, columnspan=3, sticky="ew", padx=10, pady=(0, 4))

    def _build_header(self):
        c = self.c
        f = self.frame(self.root)
        box = ctk.CTkFrame(f, fg_color="transparent")
        box.pack(side="left", padx=(14, 20), pady=6)
        self.h_ticker = self.label(box, "", 16, bold=True)
        self.h_ticker.pack(anchor="w")
        self.h_name = self.label(box, "", 11, c["muted"])
        self.h_name.pack(anchor="w")
        self.h_price = self.label(f, "-", 22, bold=True)
        self.h_price.pack(side="left", padx=(0, 20))

        self.h_stats = {}
        for key in ["Изм. за день", "Открытие", "Максимум", "Минимум", "Объём", "Дата"]:
            col = ctk.CTkFrame(f, fg_color="transparent")
            col.pack(side="left", padx=10)
            self.label(col, key, 10, c["muted"]).pack(anchor="w")
            self.h_stats[key] = self.label(col, "-", 12)
            self.h_stats[key].pack(anchor="w")

        self.theme_menu = ctk.CTkOptionMenu(
            f, values=list(THEMES), command=self.set_theme, width=110,
            fg_color=c["panel2"], button_color=c["panel2"], button_hover_color=c["border"],
            text_color=c["text"], dropdown_fg_color=c["panel"], dropdown_text_color=c["text"])
        self.theme_menu.set(self.theme)
        self.theme_menu.pack(side="right", padx=12)
        self.label(f, "Тема", 11, c["muted"]).pack(side="right")
        return f

    def _build_markets(self):
        c = self.c
        f = self.frame(self.root)
        self.label(f, "Акции", 14, bold=True).pack(anchor="w", padx=12, pady=(10, 0))
        self.cards = {}
        for title, tickers in [("Мосбиржа", data.RU_TICKERS), ("США", data.US_TICKERS)]:
            self.label(f, title, 11, c["muted"]).pack(anchor="w", padx=12, pady=(10, 4))
            grid = ctk.CTkFrame(f, fg_color="transparent")
            grid.pack(padx=8, anchor="w")
            for k, t in enumerate(tickers):
                self._card(grid, t).grid(row=k // 3, column=k % 3, padx=3, pady=3)
        return f

    def _card(self, master, ticker):
        #карты акций
        c = self.c
        selected = ticker == self.ticker
        card = ctk.CTkFrame(master, width=88, height=78, corner_radius=4, border_width=1,
                            fg_color=c["panel2"] if selected else c["panel"],
                            border_color=c["accent"] if selected else c["border"])
        card.pack_propagate(False)
        t = self.label(card, ticker, 13, bold=True)
        t.pack(pady=(6, 0))
        n = self.label(card, NAMES[ticker], 10, c["muted"])
        n.pack()
        ch = self.label(card, "", 10, c["muted"])
        ch.pack()
        for w in (card, t, n, ch):
            w.bind("<Button-1>", lambda e, tk_=ticker: self.select_ticker(tk_))
        self.cards[ticker] = (card, ch)
        return card

    def _build_chart(self):
        c = self.c
        f = self.frame(self.root)
        bar = ctk.CTkFrame(f, fg_color="transparent")
        bar.pack(fill="x", padx=10, pady=(8, 0))
        self.label(bar, "Стратегия", 11, c["muted"]).pack(side="left", padx=(0, 6))
        self.strategy_btn = ctk.CTkOptionMenu(
            bar, values=strategies.BASE, command=self._on_strategy, width=185, corner_radius=4,
            fg_color=c["panel2"], button_color=c["panel2"], button_hover_color=c["border"],
            text_color=c["text"], dropdown_fg_color=c["panel"], dropdown_text_color=c["text"],
            font=ctk.CTkFont(FONT, 12))
        if self.mode_value == "Адаптивный":
            #в адаптивном страту выбирает бот
            self.strategy_btn.set(self.prev_strategy)
            self.strategy_btn.configure(state="disabled")
        else:
            self.strategy_btn.set(self.strategy)
        self.strategy_btn.pack(side="left")
        Tooltip(self.strategy_btn, lambda: ABOUT[self.strategy])
        self.params_frame = ctk.CTkFrame(bar, fg_color="transparent")
        self.apply_btn = self.button(bar, "Применить", self.load)
        self.apply_btn.pack(side="left", padx=(10, 0))
        Tooltip(self.apply_btn, "Пересчитать сигналы с новыми параметрами и начать сначала.")
        self._build_params()

        play = ctk.CTkFrame(f, fg_color="transparent")
        play.pack(fill="x", padx=10, pady=6)
        for text, command, hint in [
                ("Сначала", self.load, "Вернуться к первой свече, счёт снова 100 000."),
                ("Старт", self.start, "Идти по свечам с выбранной задержкой."),
                ("Пауза", self.pause, "Остановиться на текущей свече."),
                ("Шаг", self.step, "Перейти на одну свечу вперёд.")]:
            b = self.button(play, text, command)
            b.pack(side="left", padx=(0, 6))
            Tooltip(b, hint)
            if text == "Старт":
                self.start_btn = b
        self.start_btn.configure(text=self._start_text())
        self.label(play, "Задержка", 11, c["muted"]).pack(side="left", padx=(14, 6))
        self.delay = ctk.CTkSlider(play, from_=20, to=1000, number_of_steps=49, width=160,
                                   button_color=c["accent"], button_hover_color=c["accent"],
                                   progress_color=c["accent"], fg_color=c["panel2"],
                                   command=self._on_delay)
        self.delay.set(self.delay_value)
        self.delay.pack(side="left")
        Tooltip(self.delay, "Пауза между свечами, когда нажата «Старт».")
        self.delay_label = self.label(play, f"{self.delay_value} мс", 11)
        self.delay_label.pack(side="left", padx=6)

        self.fig = mpf.figure(style=chart_style(c), figsize=(9, 5))
        plt.close(self.fig)  #иначе рисунки копятся в pyplot
        self.canvas = FigureCanvasTkAgg(self.fig, master=f)
        self.canvas.get_tk_widget().configure(bg=c["panel"], highlightthickness=0)
        self.canvas.get_tk_widget().pack(fill="both", expand=True, padx=6, pady=(0, 6))
        self.canvas.mpl_connect("scroll_event", self._on_scroll)
        Tooltip(self.canvas.get_tk_widget(), "Колесо мыши меняет число свечей на графике.")
        return f

    def _build_order(self):
        c = self.c
        f = self.frame(self.root)
        f.configure(width=290)
        f.pack_propagate(False)

        self.label(f, "Режим бота", 13, bold=True).pack(anchor="w", padx=14, pady=(12, 6))
        self.mode = ctk.CTkSegmentedButton(
            f, values=MODES, command=self._on_mode, corner_radius=4,
            fg_color=c["panel2"], selected_color=c["accent"], selected_hover_color=c["accent"],
            unselected_color=c["panel2"], unselected_hover_color=c["border"],
            text_color=c["text"], font=ctk.CTkFont(FONT, 12))
        self.mode.set(self.mode_value)
        self.mode.pack(fill="x", padx=14)
        #у CTkSegmentedButton нет bind, вешаем на кнопки
        for value, button in self.mode._buttons_dict.items():
            Tooltip(button, MODE_HINTS[value])
        self.mode_hint = self.label(f, "", 10, c["muted"], wraplength=260, justify="left")
        self.mode_hint.pack(anchor="w", padx=14, pady=(6, 4))
        self.choice_label = self.label(f, "", 12, bold=True)
        self.choice_label.pack(anchor="w", padx=14, pady=(0, 8))

        row = ctk.CTkFrame(f, fg_color="transparent")
        row.pack(fill="x", padx=14)
        self.label(row, "Сигнал стратегии:", 12).pack(side="left")
        self.signal_label = self.label(row, "-", 12, bold=True)
        self.signal_label.pack(side="left", padx=6)
        self.signal_hint = self.label(f, "", 10, c["muted"], wraplength=260, justify="left")
        self.signal_hint.pack(anchor="w", padx=14, pady=(0, 10))

        self.order_size = self.label(f, "", 11)
        self.order_size.pack(anchor="w", padx=14)
        self.label(f, "по цене закрытия, комиссия 0,1 %", 10, c["muted"]).pack(anchor="w", padx=14)
        btns = ctk.CTkFrame(f, fg_color="transparent")
        btns.pack(fill="x", padx=14, pady=(6, 0))
        btns.grid_columnconfigure(0, weight=1)
        btns.grid_columnconfigure(1, weight=1)
        self.buy_btn = ctk.CTkButton(btns, text="BUY", height=40, corner_radius=4,
                                     fg_color=c["green"], hover_color=c["green"],
                                     text_color="white", font=ctk.CTkFont(FONT, 14, "bold"),
                                     border_color=c["text"], command=lambda: self.manual("buy"))
        self.buy_btn.grid(row=0, column=0, sticky="ew", padx=(0, 4))
        self.sell_btn = ctk.CTkButton(btns, text="SELL", height=40, corner_radius=4,
                                      fg_color=c["red"], hover_color=c["red"],
                                      text_color="white", font=ctk.CTkFont(FONT, 14, "bold"),
                                      border_color=c["text"], command=lambda: self.manual("sell"))
        self.sell_btn.grid(row=0, column=1, sticky="ew", padx=(4, 0))
        Tooltip(self.buy_btn, "Купить на все деньги по цене закрытия текущей свечи.")
        Tooltip(self.sell_btn, "Продать все акции по цене закрытия текущей свечи.")

        self.label(f, "Счёт", 13, bold=True).pack(anchor="w", padx=14, pady=(18, 4))
        self.info = {}
        for key in ["Деньги", "Акции", "Позиция", "Капитал", "Доход", "Купил и держи",
                    "Макс. просадка", "Сделок"]:
            r = ctk.CTkFrame(f, fg_color="transparent")
            r.pack(fill="x", padx=14, pady=1)
            name = self.label(r, key, 11, c["muted"])
            name.pack(side="left")
            Tooltip(name, INFO_HINTS[key])
            self.info[key] = self.label(r, "-", 12)
            self.info[key].pack(side="right")
        return f

    def _build_bottom(self):
        c = self.c
        self.tabs = ctk.CTkTabview(
            self.root, height=210, corner_radius=6, fg_color=c["panel"], border_width=1,
            border_color=c["border"], segmented_button_fg_color=c["panel2"],
            segmented_button_selected_color=c["accent"],
            segmented_button_selected_hover_color=c["accent"],
            segmented_button_unselected_color=c["panel2"],
            segmented_button_unselected_hover_color=c["border"], text_color=c["text"])

        style = ttk.Style()
        style.theme_use("clam")
        style.layout("T.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        style.configure("T.Treeview", background=c["panel"], fieldbackground=c["panel"],
                        foreground=c["text"], rowheight=22, borderwidth=0, font=(FONT, 9))
        style.configure("T.Treeview.Heading", background=c["panel2"], foreground=c["muted"],
                        relief="flat", font=(FONT, 9, "bold"))
        style.map("T.Treeview", background=[("selected", c["panel2"])],
                  foreground=[("selected", c["text"])])
        style.map("T.Treeview.Heading", background=[("active", c["border"])])

        cols = ["Дата", "Сторона", "Цена", "Кол-во", "Комиссия", "P&L", "Кто"]
        self.journal = self._tree(self.tabs.add("История сделок"), cols, 110)
        self.journal.tag_configure("buy", foreground=c["green"])
        self.journal.tag_configure("sell", foreground=c["red"])

        tab = self.tabs.add("Сравнение стратегий")
        top = ctk.CTkFrame(tab, fg_color="transparent")
        top.pack(fill="x")
        b = self.button(top, "Сравнить все акции и стратегии", self.compare, 230)
        b.pack(side="left")
        Tooltip(b, "Прогнать каждую стратегию по каждой акции за весь период. Занимает "
                   "несколько секунд.")
        self.label(top, "таблица сохраняется в results.csv", 10, c["muted"]).pack(side="left",
                                                                                   padx=10)
        cols = ["Акция", "Стратегия", "Начало", "Конец", "Доход, %", "Купил и держи, %",
                "Макс. просадка, %", "Сделок", "Прибыльных, %"]
        self.compare_tree = self._tree(tab, cols, 85)
        if self.last_table is not None:
            self._fill_compare(self.last_table)
        return self.tabs

    def _tree(self, master, cols, width):
        box = ctk.CTkFrame(master, fg_color="transparent")
        box.pack(fill="both", expand=True, pady=(4, 0))
        tree = ttk.Treeview(box, columns=cols, show="headings", style="T.Treeview", height=6)
        for col in cols:
            tree.heading(col, text=col)
            anchor = "w" if col in ("Акция", "Стратегия", "Дата", "Кто") else "e"
            tree.column(col, width=150 if col == "Стратегия" else width, anchor=anchor)
        bar = ctk.CTkScrollbar(box, command=tree.yview)
        tree.configure(yscrollcommand=bar.set)
        tree.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        return tree

    def _build_params(self):
        for w in self.params_frame.winfo_children():
            w.destroy() #убрать карту без парам
        if self.params:
            self.params_frame.pack(side="left", padx=(10, 0), before=self.apply_btn)
        else:
            self.params_frame.pack_forget()
        self.param_vars = {}
        for key, value in self.params.items():
            name = self.label(self.params_frame, PARAM_LABELS[key], 11, self.c["muted"])
            name.pack(side="left", padx=(6, 3))
            Tooltip(name, PARAM_HINTS[key])
            var = tk.StringVar(value=self.param_text.get(key, str(value)))
            ctk.CTkEntry(self.params_frame, textvariable=var, width=46, height=28,
                         corner_radius=4, fg_color=self.c["panel2"],
                         border_color=self.c["border"], text_color=self.c["text"]).pack(side="left")
            self.param_vars[key] = var

    def _read_params(self):
        defaults = strategies.STRATEGIES[self.strategy][1]
        result = {}
        for key, var in self.param_vars.items():
            text = var.get().strip().replace(",", ".")
            need_int = isinstance(defaults[key], int)
            try:
                result[key] = int(text) if need_int else float(text)
            except ValueError:
                kind = "целое число" if need_int else "число"
                raise ValueError(f"Параметр «{PARAM_LABELS[key]}»: нужно {kind}, "
                                 f"введено «{var.get()}»") from None
        return result

    def set_theme(self, theme):
        self.pause()
        self.delay_value = int(self.delay.get())
        self.param_text = {}  #что ввели в поля
        for key, var in self.param_vars.items():
            self.param_text[key] = var.get()
        self.theme = theme
        self.c = THEMES[theme]
        for w in self.root.winfo_children():
            w.destroy()
        self._build()
        self._update_cards()
        if self.df is not None:
            self._refresh()

    #ошибки и фон
    def _background(self, func, done):
        def work():
            try:
                self.jobs.put((done, func(), None))
            except Exception as e:
                self.jobs.put((done, None, e))
        threading.Thread(target=work, daemon=True).start()

    def _poll(self):
        while not self.jobs.empty():
            done, value, err = self.jobs.get()
            try:
                if err:
                    self._error(err)
                else:
                    done(value)
            except Exception as e:
                self._error(e)
        self.root.after(100, self._poll)

    def _error(self, e):
        text = str(e) or type(e).__name__
        self.pause()
        self.set_status("Ошибка: " + text)
        messagebox.showerror("Ошибка", text, parent=self.root)

    def set_status(self, text):
        self.status_text = text
        self.status.configure(text=text)

    def select_ticker(self, ticker):
        if not self.load(ticker):
            return  #файла нет, остаемся на старой акции
        for t, (card, _) in self.cards.items():
            card.configure(fg_color=self.c["panel2"] if t == ticker else self.c["panel"],
                           border_color=self.c["accent"] if t == ticker else self.c["border"])

    def _on_strategy(self, name):
        self.strategy = name
        self.strategy_btn.set(name)
        self.params = dict(strategies.STRATEGIES[self.strategy][1])
        self.param_text = {}
        self._build_params()
        self.load()

    def _on_mode(self, value):
        self.waiting = False  #сменил режим, больше не ждем
        old = self.mode_value
        self.mode_value = value
        if value == "Адаптивный" and old != "Адаптивный":
            self.prev_strategy = self.strategy
            self.strategy = "Адаптивная"
            self.strategy_btn.configure(state="disabled")
        elif old == "Адаптивный" and value != "Адаптивный":
            self.strategy = self.prev_strategy
            self.strategy_btn.configure(state="normal")
            self.strategy_btn.set(self.strategy)
        else:
            self._refresh()
            return
        self.params = dict(strategies.STRATEGIES[self.strategy][1])
        self.param_text = {}
        self._build_params()
        self.load()

    def _on_delay(self, value):
        self.delay_label.configure(text=f"{int(value)} мс")

    def _on_scroll(self, event):
        #20 250 свечек
        if event.button == "up":
            self.window = max(20, self.window - 10)
        else:
            self.window = min(250, self.window + 10)
        if self.df is not None:
            self._draw()

    def load(self, ticker=None):
        #грузит акцию и сигналы, false если не вышло
        ticker = ticker or self.ticker
        self.pause()
        try:
            params = self._read_params()
            df = strategies.apply(self.strategy, data.load(ticker), params)
        except ValueError as e:
            self._error(e)
            return False
        self.ticker, self.params, self.df = ticker, params, df
        self.acc = backtest.Account()
        self.equity = []
        self.i = 0
        self.waiting = False
        self.start_btn.configure(text=self._start_text())
        self._enter_bar()
        first, last = self.df.index[0], self.df.index[-1]
        self.set_status(f"{ticker}: {len(self.df)} свечей, {first:%d.%m.%Y} - {last:%d.%m.%Y}. "
                        "Нажмите «Старт» или «Шаг»")
        self._refresh()
        return True

    def _update_cards(self):
        for t, (_, label) in self.cards.items():
            if not (data.DATA_DIR / f"{t}.csv").exists():
                continue
            try:
                close = data.load(t)["Close"]
            except ValueError:  #битый файл, ошибку покажет выбор акции
                continue
            change = (close.iloc[-1] / close.iloc[0] - 1) * 100
            color = self.c["green"] if change >= 0 else self.c["red"]
            label.configure(text=f"{change:+.1f} %", text_color=color)

    #сим
    def _signal(self):
        s = int(self.df["Signal"].iloc[self.i])
        last = self.i == len(self.df) - 1
        if s == 1 and self.acc.shares == 0 and not last:
            return 1
        if s == -1 and self.acc.shares > 0:
            return -1
        return 0

    def _enter_bar(self):
        date = self.df.index[self.i]
        price = self.df["Close"].iloc[self.i]
        is_last = self.i == len(self.df) - 1
        if self.mode_value in ("Авто", "Адаптивный"):
            signal = int(self.df["Signal"].iloc[self.i])
            backtest.apply_signal(self.acc, date, price, signal, is_last)
        elif is_last:
            self.acc.sell(date, price, action="Закрытие")
        self.equity.append(self.acc.equity(price))

    def _start_text(self):
        #на паузе кнопка называется продолжить
        paused = self.df is not None and 0 < self.i < len(self.df) - 1 and not self.running
        return "Продолжить" if paused else "Старт"

    def start(self):
        if self.df is None:
            self.load()
            return
        if not self.running:
            if not self.waiting and self._offer():
                return  #сигнал на текущей свече, сначала решение
            self.running = True
            self.start_btn.configure(text=self._start_text())
            self._tick()

    def _offer(self):
        #полуавто: на сигнале стоп и ждем решения
        if self.mode_value != "Полуавто" or self._signal() == 0:
            return False
        self.pause()
        self.waiting = True
        side = "BUY" if self._signal() == 1 else "SELL"
        self.set_status(f"Бот предлагает сделку. Нажмите {side} или «Шаг», чтобы пропустить")
        return True

    def _tick(self):
        if not self.running:
            return
        if not self.step() or self.waiting:
            return
        self.job = self.root.after(int(self.delay.get()), self._tick)

    def pause(self):
        self.running = False
        if self.job:
            self.root.after_cancel(self.job)
            self.job = None
        self.start_btn.configure(text=self._start_text())

    def step(self):
        skipped = self.waiting  #шаг на сигнале его пропускает
        self.waiting = False
        if self.df is None:
            return False
        if self.i >= len(self.df) - 1:
            self.pause()
            m = backtest.metrics(self._result(), self.acc.trades)
            parts = []
            for k, v in m.items():
                parts.append(f"{k} {v:.2f}" if isinstance(v, float) else f"{k} {v}")
            self.set_status("Конец истории. Итог: " + ", ".join(parts))
            return False
        self.i += 1
        self._enter_bar()
        self._refresh()
        if not self._offer() and skipped:
            self.set_status("Сигнал пропущен")
        return True

    def manual(self, side):
        #buy sell
        if self.df is None:
            return
        if self.i == len(self.df) - 1:
            self.set_status("История закончилась, сделки больше не принимаются")
            return
        date = self.df.index[self.i]
        price = self.df["Close"].iloc[self.i]
        if side == "buy":
            trade = self.acc.buy(date, price, who="Вы")
            if trade is None:
                if self.acc.shares:
                    self.set_status("Позиция уже открыта: покупка идёт на все деньги")
                else:
                    self.set_status("Не хватает денег на одну акцию")
                return
            self.set_status(f"Куплено {trade['Акций']} {self.ticker} по {money(price)}")
        else:
            trade = self.acc.sell(date, price, who="Вы")
            if trade is None:
                self.set_status("Нет акций для продажи")
                return
            self.set_status(f"Продано {trade['Акций']} {self.ticker} по {money(price)}")
        self.equity[-1] = self.acc.equity(price)
        self._refresh()
        if self.waiting:  #сделал как бот сказал, едем дальше
            self.waiting = False
            self.start()

    def _choice_text(self):
        if self.strategy != "Адаптивная" or "Выбор" not in self.df:
            return ""
        choice = self.df["Выбор"].iloc[self.i]
        if self.i < self.params["lookback"]:
            return f"Бот собирает историю: выбор с {self.params['lookback']}-го дня"
        if choice == "Деньги":
            return "Бот выбрал: сидеть в деньгах"
        return f"Бот выбрал: {choice}"

    def _result(self):
        r = self.df.iloc[: self.i + 1].copy()
        r["Equity"] = self.equity
        return r

    #рисовка
    def _refresh(self):
        #обновить все
        if self.df is None:
            return
        price = self.df["Close"].iloc[self.i]
        self._refresh_header(price)
        self._refresh_signal(price)
        self._refresh_account(price)
        self._refresh_journal()
        self._draw()

    def _refresh_header(self, price):
        #строка акции сверху
        c, df, i = self.c, self.df, self.i
        row = df.iloc[i]
        prev = df["Close"].iloc[i - 1] if i > 0 else row["Open"]
        change = (price / prev - 1) * 100
        color = c["green"] if change >= 0 else c["red"]

        currency = "RUB" if self.ticker in data.RU_TICKERS else "USD"
        self.h_ticker.configure(text=f"{self.ticker} / {currency}")
        if self.strategy == "Адаптивная":
            self.h_name.configure(text=f"{NAMES[self.ticker]}, адаптивный режим")
        else:
            self.h_name.configure(text=f"{NAMES[self.ticker]}, стратегия {self.strategy}")
        self.h_price.configure(text=money(price), text_color=color)
        self.h_stats["Изм. за день"].configure(text=f"{change:+.2f} %", text_color=color)
        self.h_stats["Открытие"].configure(text=money(row["Open"]))
        self.h_stats["Максимум"].configure(text=money(row["High"]))
        self.h_stats["Минимум"].configure(text=money(row["Low"]))
        self.h_stats["Объём"].configure(text=f"{row['Volume']:,.0f}".replace(",", " "))
        self.h_stats["Дата"].configure(text=f"{df.index[i]:%d.%m.%Y}")

    def _refresh_signal(self, price):
        #режим, сигнал, ордер
        c, df, i, acc = self.c, self.df, self.i, self.acc
        semi = self.mode_value == "Полуавто"
        if semi:
            self.mode_hint.configure(text="Бот подсказывает сделку и останавливается. "
                                          "Решение за вами: BUY, SELL или «Шаг».")
            s = self._signal()
            hint = "подтвердите кнопкой ниже" if s else "сигнала нет"
        else:
            if self.mode_value == "Адаптивный":
                p = self.params
                self.mode_hint.configure(
                    text=f"Бот сам выбирает стратегию: раз в {p['every']} дн. берёт ту, что "
                         f"заработала больше всех за последние {p['lookback']} дн. Если все "
                         "в минусе, сидит в деньгах.")
            else:
                self.mode_hint.configure(text="Бот торгует сам. BUY и SELL можно нажать вручную.")
            s = int(df["Signal"].iloc[i])
            action = "Покупка" if s == 1 else "Продажа"
            done = any(t["Дата"] == df.index[i] and t["Кто"] == "Бот" and t["Действие"] == action
                       for t in acc.trades)
            if s == 0:
                hint = "сигнала нет"
            elif done:
                hint = "бот исполнил сигнал"
            elif s == 1 and acc.shares:
                hint = "пропущен: позиция уже открыта"
            elif s == -1 and not acc.shares:
                hint = "пропущен: позиция уже закрыта"
            else:
                hint = "не исполнен"
        self.choice_label.configure(text=self._choice_text())
        texts = {1: "BUY", -1: "SELL", 0: "нет"}
        colors = {1: c["green"], -1: c["red"], 0: c["muted"]}
        self.signal_label.configure(text=texts[s], text_color=colors[s])
        self.signal_hint.configure(text=hint)
        self.buy_btn.configure(border_width=2 if semi and s == 1 else 0)
        self.sell_btn.configure(border_width=2 if semi and s == -1 else 0)
        if acc.shares:
            self.order_size.configure(text=f"Продать {acc.shares} шт. на {money(acc.shares * price)}")
        else:
            n = int(acc.cash // (price * (1 + acc.commission)))
            self.order_size.configure(text=f"Купить {n} шт. на {money(n * price)}")

    def _refresh_account(self, price):
        #счет справа
        c, df, acc = self.c, self.df, self.acc
        eq = acc.equity(price)
        ret = (eq / backtest.CAPITAL - 1) * 100
        bh = (price / df["Close"].iloc[0] - 1) * 100
        dd = backtest.max_drawdown(pd.Series(self.equity))
        closed = len([t for t in acc.trades if t["Прибыль"] is not None])
        if acc.shares:
            entry = acc.trades[-1]["Цена"]
            pos = f"{acc.shares} по {money(entry)} ({(price / entry - 1) * 100:+.2f} %)"
            pos_color = c["green"] if price >= entry else c["red"]
        else:
            pos, pos_color = "нет", c["muted"]
        self.info["Деньги"].configure(text=money(acc.cash))
        self.info["Акции"].configure(text=str(acc.shares))
        self.info["Позиция"].configure(text=pos, text_color=pos_color)
        self.info["Капитал"].configure(text=money(eq))
        self.info["Доход"].configure(text=f"{ret:+.2f} %",
                                     text_color=c["green"] if ret >= 0 else c["red"])
        self.info["Купил и держи"].configure(text=f"{bh:+.2f} %",
                                             text_color=c["green"] if bh >= 0 else c["red"])
        self.info["Макс. просадка"].configure(text=f"{dd:.2f} %",
                                              text_color=c["red"] if dd < 0 else c["text"])
        self.info["Сделок"].configure(text=str(closed))

    def _refresh_journal(self):
        #история сделок, новые сверху
        self.journal.delete(*self.journal.get_children())
        for t in reversed(self.acc.trades):
            pnl = "" if t["Прибыль"] is None else f"{t['Прибыль']:+,.2f}".replace(",", " ")
            tag = "buy" if t["Действие"] == "Покупка" else "sell"
            self.journal.insert("", "end", tags=(tag,), values=(
                f"{t['Дата']:%d.%m.%Y}", t["Действие"], money(t["Цена"]), t["Акций"],
                money(t["Комиссия"]), pnl, t["Кто"]))

    def _draw(self):
        c, df, i = self.c, self.df, self.i
        w = df.iloc[max(0, i - self.window + 1): i + 1]  #видимые свечи
        style = chart_style(c)
        self.fig.clear()
        osc = [col for col in INDICATORS if col in df]  #rsi, стохастик или macd
        ratios = [4, 1.2, 1] if osc else [4, 1]
        gs = self.fig.add_gridspec(len(ratios), 1, height_ratios=ratios, hspace=0.04)
        ax = self.fig.add_subplot(gs[0], style=style)
        ax_osc = self.fig.add_subplot(gs[1], sharex=ax, style=style) if osc else None
        ax_vol = self.fig.add_subplot(gs[-1], sharex=ax, style=style)
        self.fig.subplots_adjust(left=0.01, right=0.93, top=0.96, bottom=0.06)

        plots = []
        lines = []
        k = 0
        for col in w.columns:
            if col in SERVICE:
                continue
            if w[col].notna().any():  #mplfinance упал
                plots.append(mpf.make_addplot(w[col], ax=ax, color=LINE_COLORS[k % 3], width=1.1))
                lines.append(col)
            k += 1
        osc_lines = []
        for k, col in enumerate(osc):
            if w[col].notna().any():
                osc_lines.append(col)
                plots.append(mpf.make_addplot(w[col], ax=ax_osc, color=LINE_COLORS[(k + 1) % 3],
                                              width=1.1))

        #стрелки
        buys = pd.Series(np.nan, index=w.index)
        sells = pd.Series(np.nan, index=w.index)
        for t in self.acc.trades:
            d = t["Дата"]
            if d not in w.index:
                continue
            if t["Действие"] == "Покупка":
                buys[d] = w.at[d, "Low"] * 0.985
            else:
                sells[d] = w.at[d, "High"] * 1.015
        if buys.notna().any():
            plots.append(mpf.make_addplot(buys, ax=ax, type="scatter", marker="^",
                                          markersize=90, color=c["green"]))
        if sells.notna().any():
            plots.append(mpf.make_addplot(sells, ax=ax, type="scatter", marker="v",
                                          markersize=90, color=c["red"]))

        extra = {"addplot": plots} if plots else {}  #addplot=None mplfinance не принимает
        mpf.plot(w, ax=ax, volume=ax_vol, type="candle", xrotation=0,
                 datetime_format="%d.%m.%y", ylabel="", ylabel_lower="", **extra)

        #линия цены
        price = w["Close"].iloc[-1]
        color = c["green"] if price >= w["Open"].iloc[-1] else c["red"]
        ax.axhline(price, color=color, lw=0.8, ls="--")
        ax.text(1.002, price, f" {money(price)} ", transform=ax.get_yaxis_transform(),
                va="center", ha="left", fontsize=8, color="white", clip_on=False,
                bbox=dict(boxstyle="square,pad=0.25", fc=color, ec=color))

        if ax_osc is not None:
            if "low" in self.params:  #rsi и стохастик
                ax_osc.axhline(self.params["low"], color=c["green"], lw=0.7, ls="--")
                ax_osc.axhline(self.params["high"], color=c["red"], lw=0.7, ls="--")
                ax_osc.set_ylim(0, 100)
            else:  #macd
                ax_osc.axhline(0, color=c["muted"], lw=0.7, ls="--")
            if osc_lines:
                legend = ax_osc.legend(ax_osc.get_lines()[:len(osc_lines)], osc_lines,
                                       loc="upper left", fontsize=8, frameon=False)
                for text in legend.get_texts():
                    text.set_color(c["muted"])
            ax_osc.tick_params(labelbottom=False)
            ax_osc.yaxis.tick_right()
        ax.tick_params(labelbottom=False)
        ax_vol.yaxis.tick_right()
        ax_vol.text(0.005, 0.8, "Объём", transform=ax_vol.transAxes, color=c["muted"], fontsize=8)
        ax_vol.yaxis.set_major_formatter(FuncFormatter(
            lambda v, _: f"{v / 1e6:.0f}M" if v >= 1e6 else f"{v / 1e3:.0f}K"))
        ax_vol.yaxis.offsetText.set_visible(False)
        if "Выбор" in w:
            ax.text(0.005, 0.96, self._choice_text(), transform=ax.transAxes, va="top",
                    color=c["text"], fontsize=9)
        if lines:
            legend = ax.legend(ax.get_lines()[:len(lines)], lines, loc="upper left",
                               fontsize=8, frameon=False)
            for text in legend.get_texts():
                text.set_color(c["text"])
        self.canvas.draw_idle()

    #сравнение
    def compare(self):
        self.pause()
        self.set_status("Сравнение всех стратегий по всем акциям...")
        errors = []

        def work():
            table = backtest.compare(data.TICKERS, list(strategies.STRATEGIES),
                                     on_error=errors.append)
            return table, errors
        self._background(work, self._compared)

    def _compared(self, value):
        table, errors = value
        if errors:
            messagebox.showwarning("Сравнение", "\n".join(errors), parent=self.root)
        if table.empty:
            self.set_status("Сравнение: нет данных ни по одной акции")
            return
        self.last_table = table
        self._fill_compare(table)
        self._update_cards()
        self.tabs.set("Сравнение стратегий")
        saved = not any(e.startswith("results.csv") for e in errors)
        self.set_status(f"Сравнение готово: {len(table)} строк"
                        + (", сохранено в results.csv" if saved else ", results.csv не сохранён"))

    def _fill_compare(self, table):
        self.compare_tree.delete(*self.compare_tree.get_children())
        for row in table.itertuples(index=False):
            self.compare_tree.insert("", "end", values=list(row))


def run():
    root = ctk.CTk()
    root.geometry("1500x900")
    root.minsize(1250, 800)
    #ошибки окном, у exe нет консоли
    root.report_callback_exception = lambda *e: messagebox.showerror("Ошибка", str(e[1]), parent=root)
    LoginWindow(root, lambda user: App(root, user))
    root.mainloop()
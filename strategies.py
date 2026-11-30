import numpy as np
import pandas as pd


def levels(buy, sell):
    #сигнал по уровням: 1 где buy, -1 где sell, иначе 0
    return np.select([buy, sell], [1, -1], 0)


def crossing(fast, slow, start=0):
    #сигнал по пересечению: 1 fast пересекла slow снизу вверх, -1 сверху вниз
    above = (fast > slow).astype(float).where(slow.notna())  #nan, пока slow нет
    above.iloc[:start] = np.nan  #первые start дней не берем
    return above.diff().fillna(0).astype(int)


def sma_cross(df, fast=10, slow=30):
    if not 0 < fast < slow:
        raise ValueError("Нужно 0 < быстрая SMA < медленная SMA")
    df = df.copy()
    f = df["Close"].rolling(fast).mean()
    s = df["Close"].rolling(slow).mean()
    df[f"SMA{fast}"], df[f"SMA{slow}"] = f, s
    df["Signal"] = crossing(f, s)
    return df

def rsi(df, period=14, low=30, high=70):
    if period < 2 or not 0 < low < high < 100:
        raise ValueError("Нужно период >= 2 и 0 < нижний уровень < верхний < 100")
    df = df.copy()
    delta = df["Close"].diff()
    #сглаживание уайлдера
    gain = delta.clip(lower=0).ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    df["RSI"] = 100 - 100 / (1 + gain / loss)  # loss = 0 даёт inf и RSI = 100
    df["Signal"] = levels(df["RSI"] < low, df["RSI"] > high)
    return df

def bollinger(df, period=20, width=2.0):
    if period < 2 or width <= 0:
        raise ValueError("Нужно период >= 2 и ширина > 0")
    df = df.copy()
    mid = df["Close"].rolling(period).mean()
    std = df["Close"].rolling(period).std()
    df["BB средняя"], df["BB верхняя"], df["BB нижняя"] = mid, mid + width * std, mid - width * std
    df["Signal"] = levels(df["Close"] < df["BB нижняя"], df["Close"] > mid)
    return df

def macd(df, fast=12, slow=26, signal=9):
    if not 0 < fast < slow or signal < 1:
        raise ValueError("Нужно 0 < быстрая EMA < медленная EMA и сигнальная >= 1")
    df = df.copy()
    line = (df["Close"].ewm(span=fast, adjust=False).mean()
            - df["Close"].ewm(span=slow, adjust=False).mean())
    sig = line.ewm(span=signal, adjust=False).mean()
    df["MACD"], df["Сигнальная"] = line, sig
    df["Signal"] = crossing(line, sig, start=slow)  #пока ema не устоялась, сигналов нет
    return df

def stochastic(df, period=14, low=20, high=80):
    if period < 2 or not 0 < low < high < 100:
        raise ValueError("Нужно период >= 2 и 0 < нижний уровень < верхний < 100")
    df = df.copy()
    lo = df["Low"].rolling(period).min()
    hi = df["High"].rolling(period).max()
    #где цена закрытия внутри диапазона последних period дней: 0 у минимума, 100 у максимума
    df["Стохастик"] = (df["Close"] - lo) / (hi - lo) * 100  #hi = lo nan, сигнала нет
    df["Signal"] = levels(df["Стохастик"] < low, df["Стохастик"] > high)
    return df


def breakout(df, entry=20, exit=10):
    if entry < 2 or exit < 2:
        raise ValueError("Нужно окно входа и выхода >= 2 дней")
    df = df.copy()
    #канал по прошлым дням, без сегодняшней свечи, иначе цена не сможет его пробить
    df["Канал верх"] = df["High"].rolling(entry).max().shift(1)
    df["Канал низ"] = df["Low"].rolling(exit).min().shift(1)
    df["Signal"] = levels(df["Close"] > df["Канал верх"], df["Close"] < df["Канал низ"])
    return df


def buy_hold(df):
    df = df.copy()
    df["Signal"] = [1] + [0] * (len(df) - 1)  #купить в первый день
    return df


def adaptive(df, lookback=120, every=20):
    """
    бот сам выбирает страту
    раз в every дней смотрит какая из простых стратегий (список base) заработала больше всех
    за последние lookback дней и дальше повторяет ее позицию (в акциях или в деньгах)
    если у всех доход за это время отрицательный, бот сидит в деньгах
    используются только прошлые цены будущее не подсматривается
    """
    import backtest  #backtest сам импортирует strategies

    if lookback < 20 or every < 1:
        raise ValueError("Нужно окно >= 20 дней и пересмотр >= 1 дня")
    df = df.copy()
    returns, in_market = {}, {}
    for name in BASE:
        result, _ = backtest.run(apply(name, df))
        equity = result["Equity"]
        returns[name] = equity / equity.shift(lookback) - 1  #доход за последние lookback дней
        in_market[name] = result["Shares"] > 0
    choice, want = [], []  #want: 1, если выбранная стратегия сейчас держит акции
    current = "Деньги"
    for i in range(len(df)):
        if i >= lookback and (i - lookback) % every == 0:
            best = max(BASE, key=lambda name: returns[name].iloc[i])
            current = best if returns[best].iloc[i] > 0 else "Деньги"
        choice.append(current)
        want.append(int(current != "Деньги" and in_market[current].iloc[i]))
    want = pd.Series(want, index=df.index)
    df["Выбор"] = choice
    df["Signal"] = want.diff().fillna(want.iloc[0]).astype(int)
    return df


#функция, парам
STRATEGIES = {
    "Пересечение SMA": (sma_cross, {"fast": 10, "slow": 30}),
    "RSI": (rsi, {"period": 14, "low": 30, "high": 70}),
    "Полосы Боллинджера": (bollinger, {"period": 20, "width": 2.0}),
    "MACD": (macd, {"fast": 12, "slow": 26, "signal": 9}),
    "Стохастик": (stochastic, {"period": 14, "low": 20, "high": 80}),
    "Пробой канала": (breakout, {"entry": 20, "exit": 10}),
    "Купил и держи": (buy_hold, {}),
    "Адаптивная": (adaptive, {"lookback": 120, "every": 20}),
}
BASE = [name for name in STRATEGIES if name != "Адаптивная"]  #выбор

def apply(name, df, params=None):
    func, defaults = STRATEGIES[name]
    return func(df, **{**defaults, **(params or {})})

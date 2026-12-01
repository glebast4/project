#бектест
import math

import pandas as pd

COMMISSION = 0.001  #0,1% от сделки
CAPITAL = 100_000.0


class Account:
    #счет только лонг
    def __init__(self, capital=CAPITAL, commission=COMMISSION):
        self.cash, self.shares, self.commission = float(capital), 0, commission
        self.trades = []

    def buy(self, date, price, who="Бот"):
        #уже куплено - none
        n = math.floor(self.cash / (price * (1 + self.commission)))
        if self.shares or n == 0:
            return None
        fee = n * price * self.commission
        self.cash -= n * price + fee
        self.shares = n
        trade = {"Дата": date, "Действие": "Покупка", "Цена": price, "Акций": n,
                 "Комиссия": fee, "Прибыль": None, "Кто": who}
        self.trades.append(trade)
        return trade

    def sell(self, date, price, who="Бот", action="Продажа"):
        #нечего продавать - none
        if not self.shares:
            return None
        fee = self.shares * price * self.commission
        self.cash += self.shares * price - fee
        buy = self.trades[-1]
        profit = self.shares * price - fee - (buy["Акций"] * buy["Цена"] + buy["Комиссия"])
        trade = {"Дата": date, "Действие": action, "Цена": price, "Акций": self.shares,
                 "Комиссия": fee, "Прибыль": profit, "Кто": who}
        self.trades.append(trade)
        self.shares = 0
        return trade

    def equity(self, price):
        return self.cash + self.shares * price


def apply_signal(acc, date, price, signal, is_last):
    #действия бота на свечке
    if signal == 1 and not is_last:
        acc.buy(date, price)
    elif signal == -1:
        acc.sell(date, price)
    if is_last:
        acc.sell(date, price, action="Закрытие")


def run(df, capital=CAPITAL, commission=COMMISSION):
    #прогон бота
    acc = Account(capital, commission)
    cash_col, shares_col = [], []
    last = len(df) - 1
    for i, (date, price, signal) in enumerate(zip(df.index, df["Close"], df["Signal"])):
        apply_signal(acc, date, price, signal, i == last)
        cash_col.append(acc.cash)
        shares_col.append(acc.shares)
    out = df.copy()
    out["Cash"], out["Shares"] = cash_col, shares_col
    out["Equity"] = out["Cash"] + out["Shares"] * out["Close"]
    return out, acc.trades


def max_drawdown(equity):
    return float((equity / equity.cummax() - 1).min() * 100)


def metrics(result, trades, capital=CAPITAL):
    closed = [t["Прибыль"] for t in trades if t["Прибыль"] is not None]
    close = result["Close"]
    return {
        "Доход, %": (result["Equity"].iloc[-1] / capital - 1) * 100,
        "Купил и держи, %": (close.iloc[-1] / close.iloc[0] - 1) * 100,
        "Макс. просадка, %": max_drawdown(result["Equity"]),
        "Сделок": len(closed),
        "Прибыльных, %": (sum(p > 0 for p in closed) / len(closed) * 100) if closed else 0.0,
    }


def compare(tickers, strategy_names, on_error=print):
    import data
    import strategies

    rows = []
    for ticker in tickers:
        try:
            df = data.load(ticker)
        except Exception as e:  #невалидная акция не роняет
            on_error(f"{ticker}: {e}")
            continue
        for name in strategy_names:
            result, trades = run(strategies.apply(name, df))
            rows.append({"Акция": ticker, "Стратегия": name,
                         "Начало": df.index[0].date(), "Конец": df.index[-1].date(),
                         **metrics(result, trades)})
    table = pd.DataFrame(rows)
    if not table.empty:
        table = table.round(2)
        try:
            table.to_csv(data.ROOT / "results.csv", index=False, encoding="utf-8-sig")  #рядом с exe
        except OSError:  #открыт в экселе
            on_error("results.csv не сохранён: закройте его в другой программе")
    return table

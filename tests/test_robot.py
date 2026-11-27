import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
import backtest
import data
import strategies


def candles(closes):
    idx = pd.date_range("2024-01-01", periods=len(closes), freq="D", name="Date")
    c = pd.Series(closes, index=idx, dtype=float)
    return pd.DataFrame({"Open": c, "High": c, "Low": c, "Close": c, "Volume": 1000.0})


def test_sma_cross_buy_then_sell():
    prices = list(range(30, 10, -1)) + list(range(10, 40)) + list(range(40, 10, -1))
    s = strategies.sma_cross(candles(prices), fast=3, slow=8)["Signal"]
    buys, sells = list(s[s == 1].index), list(s[s == -1].index)
    assert len(buys) == 1 and len(sells) == 1
    assert buys[0] < sells[0]
    assert s.iloc[:8].eq(0).all()


def test_rsi_buy_low_sell_high():
    df = strategies.rsi(candles(list(range(100, 70, -1)) + list(range(70, 110))), period=5)
    assert df["Signal"].iloc[:5].eq(0).all()
    assert df["RSI"].iloc[20] < 30 and df["Signal"].iloc[20] == 1
    assert df["RSI"].iloc[-1] > 70 and df["Signal"].iloc[-1] == -1


def test_bollinger_buy_below_lower_sell_above_mid():
    prices = [100.0, 101.0] * 10 + [90.0] + [100.0, 101.0, 102.0, 103.0]
    df = strategies.bollinger(candles(prices), period=20, width=2)
    assert df["Signal"].iloc[20] == 1
    assert df["Signal"].iloc[-1] == -1
    assert df["Signal"].iloc[:19].eq(0).all()


def test_macd_buy_on_rise_sell_on_fall():
    prices = list(range(80, 40, -1)) + list(range(40, 100)) + list(range(100, 50, -1))
    s = strategies.macd(candles(prices), fast=5, slow=12, signal=4)["Signal"]
    buys, sells = list(s[s == 1].index), list(s[s == -1].index)
    assert len(buys) == 1 and len(sells) == 1 and buys[0] < sells[0]
    assert s.iloc[:13].eq(0).all()


def test_stochastic_levels():
    df = strategies.stochastic(candles(list(range(100, 70, -1)) + list(range(70, 110))), period=5)
    assert df["Signal"].iloc[:4].eq(0).all()
    assert df["Стохастик"].iloc[20] == 0 and df["Signal"].iloc[20] == 1
    assert df["Стохастик"].iloc[-1] == 100 and df["Signal"].iloc[-1] == -1


def test_breakout_uses_only_past_days():
    prices = [100.0, 101.0] * 10 + [105.0] + [100.0] * 5 + [95.0]
    df = strategies.breakout(candles(prices), entry=20, exit=5)
    assert df["Signal"].iloc[20] == 1
    assert df["Signal"].iloc[-1] == -1
    assert df["Signal"].iloc[:20].eq(0).all()
    assert df["Канал верх"].iloc[20] == 101.0


def test_buy_hold_single_buy():
    s = strategies.buy_hold(candles([1, 2, 3, 4]))["Signal"]
    assert list(s) == [1, 0, 0, 0]


def test_adaptive_follows_best_strategy():
    df = strategies.adaptive(candles(range(100, 200)), lookback=20, every=5)
    assert df["Выбор"].iloc[30] == "Купил и держи"
    assert df["Signal"].iloc[20] == 1 and df["Signal"].iloc[:20].eq(0).all()
    df = strategies.adaptive(candles(range(200, 100, -1)), lookback=20, every=5)
    assert (df["Выбор"].iloc[20:] == "Деньги").all() and df["Signal"].eq(0).all()


def test_adaptive_does_not_look_ahead():
    prices = [100 + 10 * np.sin(i / 7) + i * 0.2 for i in range(200)]
    k = 150
    full = strategies.adaptive(candles(prices), lookback=30, every=10)
    changed = prices[:k] + [p * 3 for p in prices[k:]]
    other = strategies.adaptive(candles(changed), lookback=30, every=10)
    assert full["Signal"].iloc[:k - 1].equals(other["Signal"].iloc[:k - 1])
    assert full["Выбор"].iloc[:k - 1].equals(other["Выбор"].iloc[:k - 1])


def test_money_with_commission():
    df = candles([100, 110])
    df["Signal"] = [1, -1]
    result, trades = backtest.run(df, capital=10_000, commission=0.001)
    n = math.floor(10_000 / (100 * 1.001))
    assert trades[0]["Акций"] == n == 99
    cash_after_buy = 10_000 - n * 100 * 1.001
    assert result["Cash"].iloc[0] == pytest.approx(cash_after_buy)
    final = cash_after_buy + n * 110 * 0.999
    assert result["Equity"].iloc[-1] == pytest.approx(final)
    assert trades[1]["Прибыль"] == pytest.approx(n * 110 * 0.999 - n * 100 * 1.001)


def test_open_position_closed_at_end_and_metrics():
    df = candles([100, 90, 120])
    df["Signal"] = [1, 0, 0]
    result, trades = backtest.run(df, capital=1000, commission=0.0)
    assert [t["Действие"] for t in trades] == ["Покупка", "Закрытие"]
    m = backtest.metrics(result, trades, capital=1000)
    assert m["Доход, %"] == pytest.approx(20)
    assert m["Купил и держи, %"] == pytest.approx(20)
    assert m["Макс. просадка, %"] == pytest.approx(-10)
    assert m["Сделок"] == 1 and m["Прибыльных, %"] == 100


def test_account_manual_trades():
    acc = backtest.Account(capital=1000, commission=0.0)
    assert acc.sell("d1", 10) is None
    assert acc.buy("d1", 10, who="Вы")["Акций"] == 100
    assert acc.buy("d2", 10) is None
    t = acc.sell("d3", 12, who="Вы")
    assert t["Прибыль"] == pytest.approx(200) and t["Кто"] == "Вы"
    assert acc.equity(50) == pytest.approx(1200)
    assert backtest.Account(capital=5).buy("d", 10) is None


def test_bot_step_by_step_equals_backtest():
    df = strategies.sma_cross(candles(list(range(30, 10, -1)) + list(range(10, 40))
                                      + list(range(40, 10, -1))), fast=3, slow=8)
    acc = backtest.Account()
    for i, (date, price, s) in enumerate(zip(df.index, df["Close"], df["Signal"])):
        backtest.apply_signal(acc, date, price, s, i == len(df) - 1)
    result, trades = backtest.run(df)
    assert acc.trades == trades
    assert acc.cash == pytest.approx(result["Equity"].iloc[-1])


def test_moex_pages_are_joined(monkeypatch, tmp_path):
    pages = [[["2024-01-02 00:00:00", 1, 2, 0.5, 1.5, 10], ["2024-01-03 00:00:00", 2, 3, 1, 2.5, 20]],
             [["2024-01-04 00:00:00", 3, 4, 2, 3.5, 30]],
             []]
    starts = []

    class FakeSession:
        def get(self, url, params, **kwargs):
            starts.append(params["start"])
            page = pages[len(starts) - 1]

            class Resp:
                def raise_for_status(self):
                    pass

                def json(self):
                    return {"candles": {"data": page}}
            return Resp()

    monkeypatch.setattr(data, "_session", lambda use_proxy=False: FakeSession())
    monkeypatch.setattr(data, "DATA_DIR", tmp_path)
    df = data.load("SBER")
    assert starts == [0, 2, 3]
    assert list(df["Close"]) == [1.5, 2.5, 3.5]
    assert list(df.columns) == data.COLUMNS and df.index.is_monotonic_increasing
    assert (tmp_path / "SBER.csv").exists() and not list(tmp_path.glob("*.tmp"))
    assert data.load("SBER")["Close"].tolist() == [1.5, 2.5, 3.5] and len(starts) == 3


def test_moex_falls_back_to_proxy(monkeypatch, tmp_path):
    calls = []

    class Resp:
        def __init__(self, page):
            self.page = page

        def raise_for_status(self):
            pass

        def json(self):
            return {"candles": {"data": self.page}}

    class FakeSession:
        def __init__(self, use_proxy=False):
            self.use_proxy = use_proxy

        def get(self, url, params, **kwargs):
            calls.append(self.use_proxy)
            if not self.use_proxy:
                raise data.requests.ConnectionError("напрямую закрыто")
            return Resp([["2024-01-02 00:00:00", 1, 2, 0.5, 1.5, 10]] if params["start"] == 0 else [])

    monkeypatch.setattr(data, "_session", FakeSession)
    monkeypatch.setattr(data, "DATA_DIR", tmp_path)
    assert data.load("SBER")["Close"].tolist() == [1.5]
    assert calls == [False, True, True]


def test_broken_write_leaves_no_cache(monkeypatch, tmp_path):
    def broken_to_csv(self, path, *args, **kwargs):
        Path(path).write_text("Date,Open,High\n2024-01-02,1")
        raise OSError("программу закрыли во время записи")

    monkeypatch.setattr(data, "_from_moex", lambda t: candles([1.0, 2.0, 3.0]))
    monkeypatch.setattr(data, "DATA_DIR", tmp_path)
    monkeypatch.setattr(pd.DataFrame, "to_csv", broken_to_csv)
    with pytest.raises(OSError):
        data.load("SBER")
    assert not (tmp_path / "SBER.csv").exists()


def test_max_drawdown():
    assert backtest.max_drawdown(pd.Series([100, 120, 90, 130, 117])) == pytest.approx(-25)
    assert backtest.max_drawdown(pd.Series([1, 2, 3])) == 0

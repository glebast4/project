import sys
from pathlib import Path

import pandas as pd

RU_TICKERS = ["SBER", "GAZP", "LKOH", "ROSN", "GMKN", "NVTK", "VTBR", "MGNT", "YDEX", "MOEX"]
US_TICKERS = ["AAPL", "MSFT"]
TICKERS = RU_TICKERS + US_TICKERS
COLUMNS = ["Open", "High", "Low", "Close", "Volume"]

ROOT = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
DATA_DIR = ROOT / "data"


def load(ticker):
    #инфа из файла data/<ТИКЕР>.csv
    path = DATA_DIR / f"{ticker}.csv"
    if not path.exists():
        raise ValueError(f"Нет файла с ценами {ticker}: положите {ticker}.csv в папку data")
    try:
        df = pd.read_csv(path, index_col="Date", parse_dates=True)[COLUMNS]
    except (ValueError, KeyError):  #пустой файл или не те столбцы
        df = None
    if df is None or df.empty:
        raise ValueError(f"Файл {ticker}.csv испорчен: нужны столбцы Date, " + ", ".join(COLUMNS))
    return df

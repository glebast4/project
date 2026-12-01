import sys
import threading
from pathlib import Path

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

RU_TICKERS = ["SBER", "GAZP", "LKOH", "ROSN", "GMKN", "NVTK", "VTBR", "MGNT", "YDEX", "MOEX"]
US_TICKERS = ["AAPL", "MSFT"]
TICKERS = RU_TICKERS + US_TICKERS
START, END = "2021-01-01", "2025-12-31"
COLUMNS = ["Open", "High", "Low", "Close", "Volume"]

ROOT = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
DATA_DIR = ROOT / "data"
# Сертификат iss.moex.com выдан НУЦ Минцифры; его корня нет в certifi.
MOEX_CA = ROOT / "certs" / "russian_trusted_root_ca.pem"
MOEX_URL = ("https://iss.moex.com/iss/engines/stock/markets/shares/boards/TQBR/"
            "securities/{}/candles.json")

def load(ticker):
    #инфа из кэша
    path = DATA_DIR / f"{ticker}.csv"
    if path.exists():
        return pd.read_csv(path, index_col="Date", parse_dates=True)
    if ticker in RU_TICKERS:
        df = _from_moex(ticker)
    elif ticker in US_TICKERS:
        df = _from_yahoo(ticker)
    else:
        raise ValueError(f"Неизвестный тикер: {ticker}")
    if df.empty:
        raise ValueError(f"Нет данных по тикеру {ticker} за {START} – {END}")
    DATA_DIR.mkdir(exist_ok=True)
    #tmp файл
    tmp = path.with_suffix(f".{threading.get_ident()}.tmp")
    df.to_csv(tmp)
    tmp.replace(path)
    return df

def _from_moex(ticker):
    rows, start = [], 0
    use_proxy = False
    while True:
        params = {"from": START, "till": END, "interval": 24, "start": start,
                  "iss.meta": "off", "candles.columns": "begin,open,high,low,close,volume"}
        try:
            r = _session(use_proxy).get(MOEX_URL.format(ticker), params=params,
                                        timeout=(30, 120), verify=MOEX_CA)
        except (requests.ConnectionError, requests.Timeout):
            if use_proxy:
                raise
            use_proxy = True  #через прокси
            continue
        r.raise_for_status()
        page = r.json()["candles"]["data"]
        if not page:
            break
        rows += page
        start += len(page)  #iss 500 свечек
    df = pd.DataFrame(rows, columns=["Date"] + COLUMNS)
    df["Date"] = pd.to_datetime(df["Date"]).dt.normalize()
    return df.set_index("Date").astype(float)

def _session(use_proxy=False):
    s = requests.Session()
    s.trust_env = use_proxy
    retry = Retry(total=4, connect=1, backoff_factor=2,
                  status_forcelist=[429, 500, 502, 503, 504])
    s.mount("https://", HTTPAdapter(max_retries=retry))
    return s

def _from_yahoo(ticker):
    import yfinance as yf  #usa
    end = pd.Timestamp(END) + pd.Timedelta(days=1)  #yfinance не включает end, поэтому +1 день
    df = yf.download(ticker, start=START, end=end.strftime("%Y-%m-%d"), auto_adjust=False,
                     multi_level_index=False, progress=False)
    df.index.name = "Date"
    return df[COLUMNS].astype(float)

"""
data.py
Chargement des donnees : prix historiques + chaines d'options via yfinance.
Les prix sont mis en cache en local (dossier data_cache/) pour que les backtests
soient reproductibles. Si pas d'internet, je bascule sur des donnees synthetiques
(et l'appli l'affiche clairement, pour pas se mentir).
"""
import os
import zlib
import datetime as dt
import time
import threading
import functools

import numpy as np
import pandas as pd

from greeks import implied_vol

CACHE_DIR = "data_cache"
RISK_FREE = 0.04  # taux sans risque simplifie, a remplacer par une vraie courbe plus tard


def ttl_cache(seconds):
    """Cache qui expire : la donnee est re-telechargee apres `seconds` secondes.
    (avant j'avais un lru_cache, donc les donnees ne bougeaient plus tant que l'appli tournait)"""
    def deco(fn):
        store, lock = {}, threading.Lock()

        @functools.wraps(fn)
        def wrap(*args):
            now = time.time()
            with lock:
                hit = store.get(args)
                if hit and now - hit[0] < seconds:
                    return hit[1]
            val = fn(*args)
            with lock:
                store[args] = (now, val)
            return val
        wrap.cache_clear = store.clear
        return wrap
    return deco


DEV_MODE = os.environ.get("QT_DEV") == "1"


def _seed(ticker):
    return zlib.crc32(ticker.encode()) % (2 ** 32)


# ---------------------------------------------------------------- prix

def synthetic_prices(ticker, n=2600):
    """GBM avec 2 regimes de vol, juste pour faire tourner l'appli hors ligne."""
    rng = np.random.default_rng(_seed(ticker))
    regime = np.cumsum(rng.random(n) < 0.01) % 2
    vol = np.where(regime == 0, 0.15, 0.35) / np.sqrt(252)
    rets = 0.07 / 252 + vol * rng.standard_normal(n)
    close = 100 * np.exp(np.cumsum(rets))
    idx = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=n)
    high = close * (1 + np.abs(rng.normal(0, 0.006, n)))
    low = close * (1 - np.abs(rng.normal(0, 0.006, n)))
    open_ = np.r_[close[0], close[:-1]] * (1 + rng.normal(0, 0.002, n))
    volume = rng.integers(1e6, 5e6, n)
    return pd.DataFrame({"Open": open_, "High": np.maximum.reduce([high, open_, close]),
                         "Low": np.minimum.reduce([low, open_, close]), "Close": close,
                         "Volume": volume}, index=idx)


@ttl_cache(120)
def get_prices(ticker, start="2012-01-01"):
    """Renvoie (DataFrame OHLCV, source) avec source = 'LIVE' / 'CACHE' / 'SYNTH'."""
    ticker = ticker.upper().strip()
    os.makedirs(CACHE_DIR, exist_ok=True)
    path = os.path.join(CACHE_DIR, f"{ticker}.csv")
    try:
        import yfinance as yf
        df = yf.download(ticker, start=start, auto_adjust=True, progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df = df[["Open", "High", "Low", "Close", "Volume"]].dropna()
        if len(df) < 50:
            raise ValueError("pas assez de donnees")
        df.to_csv(path)
        return df, "LIVE"
    except Exception:
        if os.path.exists(path):
            df = pd.read_csv(path, index_col=0, parse_dates=True)
            return df, "CACHE"
        return synthetic_prices(ticker), "SYNTH"


# ---------------------------------------------------------------- options

def synthetic_chain(spot, n_exp=8):
    """Chaine d'options fictive avec un skew realiste (vol plus haute sur les puts OTM)."""
    rng = np.random.default_rng(42)
    rows = []
    today = dt.date.today()
    for i, days in enumerate([7, 14, 30, 60, 91, 182, 273, 365][:n_exp]):
        T = days / 365
        for K in np.arange(0.7, 1.31, 0.025) * spot:
            m = np.log(K / spot) / np.sqrt(T)
            iv = 0.18 + 0.02 * np.sqrt(T) - 0.10 * m + 0.08 * m ** 2
            iv = max(iv, 0.05)
            # OI des puts concentre sous le spot (protection), calls au dessus (overwriting)
            x = K / spot - 1
            base = 1 / (1 + i * 0.3)
            oi_call = int(6000 * np.exp(-((x - 0.03) / 0.06) ** 2) * (0.5 + rng.random()) * base)
            oi_put = int(9000 * np.exp(-((x + 0.06) / 0.08) ** 2) * (0.5 + rng.random()) * base)
            for kind, oi in (("call", oi_call), ("put", oi_put)):
                rows.append({"type": kind, "strike": K, "T": T, "iv": iv, "oi": oi,
                             "expiry": str(today + dt.timedelta(days=days))})
    return pd.DataFrame(rows)


@ttl_cache(300)
def get_option_chain(ticker, max_exp=8):
    """Renvoie (chain DataFrame, spot, source). IV recalculee moi-meme a partir du mid."""
    ticker = ticker.upper().strip()
    try:
        import yfinance as yf
        tk = yf.Ticker(ticker)
        spot = float(tk.history(period="5d")["Close"].iloc[-1])
        expiries = tk.options[:max_exp]
        if not expiries:
            raise ValueError("pas d'options")
        today = dt.date.today()
        rows = []
        for exp in expiries:
            T = max((dt.date.fromisoformat(exp) - today).days, 1) / 365
            ch = tk.option_chain(exp)
            for kind, df in (("call", ch.calls), ("put", ch.puts)):
                df = df[(df["bid"] > 0) & (df["ask"] > 0)]
                df = df[(df["strike"] > 0.6 * spot) & (df["strike"] < 1.4 * spot)]
                for _, o in df.iterrows():
                    mid = 0.5 * (o["bid"] + o["ask"])
                    iv = implied_vol(mid, spot, o["strike"], T, RISK_FREE, kind)
                    rows.append({"type": kind, "strike": float(o["strike"]), "T": T, "iv": iv,
                                 "oi": int(o["openInterest"]) if pd.notna(o["openInterest"]) else 0,
                                 "expiry": exp})
        chain = pd.DataFrame(rows).dropna(subset=["iv"])
        chain = chain[(chain["iv"] > 0.01) & (chain["iv"] < 3)]
        if len(chain) < 20:
            raise ValueError("chaine trop petite")
        return chain, spot, "LIVE"
    except Exception:
        df, _ = get_prices(ticker)
        spot = float(df["Close"].iloc[-1])
        return synthetic_chain(spot, max_exp), spot, "SYNTH"


# ---------------------------------------------------------------- live

QUOTES = [("SPY", "S&P 500"), ("QQQ", "NASDAQ"), ("IWM", "R2000"), ("^VIX", "VIX"), ("^TNX", "US 10Y"),
          ("GLD", "OR"), ("CL=F", "WTI"), ("EURUSD=X", "EUR/USD"), ("BTC-USD", "BTC")]

try:
    from zoneinfo import ZoneInfo
    NY = ZoneInfo("America/New_York")
except Exception:          # vieux Python / pas de base tz
    NY = None


def market_status():
    """Ouvert / ferme pour le NYSE (sans les jours feries)."""
    now = dt.datetime.now(NY) if NY else dt.datetime.utcnow() - dt.timedelta(hours=5)
    if now.weekday() >= 5:
        return "FERME", now
    t = now.hour * 60 + now.minute
    if 9 * 60 + 30 <= t < 16 * 60:
        return "OUVERT", now
    if 4 * 60 <= t < 9 * 60 + 30:
        return "PRE-MARKET", now
    if 16 * 60 <= t < 20 * 60:
        return "AFTER-HOURS", now
    return "FERME", now


_synth_state = {}


SYNTH_BASE = {"SPY": 675, "QQQ": 610, "IWM": 245, "^VIX": 16, "^TNX": 4.1, "GLD": 380, "CL=F": 62,
              "EURUSD=X": 1.16, "BTC-USD": 92000}


def _synth_quote(t):
    """Petite marche aleatoire pour tester le live sans internet (mode dev uniquement)."""
    rng = np.random.default_rng()
    base, prev = _synth_state.get(t, (None, None))
    if base is None:
        r0 = np.random.default_rng(_seed(t))
        prev = float(SYNTH_BASE.get(t, r0.uniform(20, 500)))
        base = prev * (1 + r0.normal(0, 0.01))
    base *= 1 + rng.normal(0, 0.0008)
    _synth_state[t] = (base, prev)
    return base, base / prev - 1


def _fetch_quotes():
    """Dernier prix + variation du jour pour le bandeau. Renvoie ({ticker: (prix, var)}, source)."""
    tickers = [t for t, _ in QUOTES]
    try:
        import yfinance as yf
        intr = yf.download(tickers, period="1d", interval="1m", prepost=True, progress=False, threads=True)
        daily = yf.download(tickers, period="5d", interval="1d", progress=False, threads=True)
        out = {}
        for t in tickers:
            s = intr["Close"][t].dropna() if t in intr["Close"] else pd.Series(dtype=float)
            d = daily["Close"][t].dropna()
            if len(d) < 2:
                continue
            last = float(s.iloc[-1]) if len(s) else float(d.iloc[-1])
            prev = float(d.iloc[-2])
            out[t] = (last, last / prev - 1)
        if not out:
            raise ValueError("aucune cotation")
        return out, "LIVE"
    except Exception:
        if DEV_MODE:
            return {t: _synth_quote(t) for t in tickers}, "SYNTH"
        return {}, "OFFLINE"


def _synth_intraday(ticker):
    status, now = market_status()
    end = now.replace(tzinfo=None, second=0, microsecond=0)
    start = end.replace(hour=9, minute=30)
    if end <= start:
        start, end = start - dt.timedelta(days=1), start - dt.timedelta(days=1, hours=-6, minutes=30)
    idx = pd.date_range(start, min(end, start + dt.timedelta(hours=6, minutes=30)), freq="1min")
    rng = np.random.default_rng(_seed(ticker) + len(idx))
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.0007, len(idx))))
    high = close * (1 + np.abs(rng.normal(0, 0.0004, len(idx))))
    low = close * (1 - np.abs(rng.normal(0, 0.0004, len(idx))))
    open_ = np.r_[close[0], close[:-1]]
    vol = rng.integers(2e4, 2e5, len(idx)) * (1 + 2 * np.exp(-np.arange(len(idx)) / 30))
    return pd.DataFrame({"Open": open_, "High": np.maximum(high, open_), "Low": np.minimum(low, open_),
                         "Close": close, "Volume": vol}, index=idx)


@ttl_cache(20)
def get_intraday(ticker):
    """Barres 1 minute de la derniere seance. Renvoie (df ou None, source)."""
    try:
        import yfinance as yf
        df = yf.download(ticker, period="1d", interval="1m", progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df = df[["Open", "High", "Low", "Close", "Volume"]].dropna()
        if df.empty:
            raise ValueError("vide")
        if df.index.tz is not None:
            df.index = df.index.tz_convert("America/New_York").tz_localize(None)
        return df, "LIVE"
    except Exception:
        if DEV_MODE:
            return _synth_intraday(ticker), "SYNTH"
        return None, "OFFLINE"


class LiveFeed:
    """Thread en arriere-plan qui rafraichit les cotations toutes les `every` secondes.
    L'interface lit juste le dernier snapshot -> elle ne bloque jamais sur Yahoo."""

    def __init__(self, every=10):
        self.every = every
        self.snapshot = ({}, "CONNEXION...")
        self.updated = None
        self._started = False
        self._lock = threading.Lock()

    def _loop(self):
        while True:
            try:
                snap = _fetch_quotes()
            except Exception:
                snap = ({}, "OFFLINE")
            with self._lock:
                self.snapshot = snap
                self.updated = dt.datetime.now()
            time.sleep(self.every)

    def get(self):
        if not self._started:
            self._started = True
            threading.Thread(target=self._loop, daemon=True).start()
        with self._lock:
            return self.snapshot[0], self.snapshot[1], self.updated


FEED = LiveFeed(every=10)


def get_quotes():
    q, src, _ = FEED.get()
    return q, src


def rf_daily(index, fallback=0.02):
    """Taux sans risque journalier (T-bill 3 mois, ^IRX) aligne sur un index de dates.
    Renvoie (serie, source). Sans donnees : taux constant `fallback`."""
    index = pd.DatetimeIndex(index)
    try:
        irx, src = get_prices("^IRX", "2000-01-01")
        if src == "SYNTH":
            raise ValueError
        r = irx["Close"].astype(float) / 100
        r.index = pd.DatetimeIndex(r.index).tz_localize(None) if r.index.tz is not None else pd.DatetimeIndex(r.index)
        r = r.reindex(index.union(r.index)).ffill().reindex(index).fillna(fallback)
        return r / 252, "T-bill 3 mois"
    except Exception:
        return pd.Series(fallback / 252, index=index), f"constant {fallback:.0%}"

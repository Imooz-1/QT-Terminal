"""
strategies.py
Chaque strategie prend une serie de prix (close) et renvoie une position cible
entre -1 et 1 pour chaque jour. Le decalage d'un jour (pour eviter le lookahead)
est fait dans le moteur de backtest, pas ici.
"""
import numpy as np
import pandas as pd


def sma_cross(close, fast=50, slow=200, allow_short=False):
    """Long quand la moyenne courte est au dessus de la longue."""
    f, s = close.rolling(int(fast)).mean(), close.rolling(int(slow)).mean()
    pos = (f > s).astype(float)
    if allow_short:
        pos = pos.replace(0.0, -1.0)
    return pos.where(s.notna(), 0.0)


def time_series_momentum(close, lookback=252, skip=21, allow_short=False):
    """Momentum classique 12-1 : signe du rendement de t-lookback a t-skip."""
    lookback, skip = int(lookback), int(skip)
    mom = close.shift(skip) / close.shift(lookback) - 1
    pos = np.sign(mom)
    if not allow_short:
        pos = pos.clip(lower=0)
    return pos.fillna(0.0)


def mean_reversion(close, window=20, entry=2.0, allow_short=False):
    """Z-score du prix vs sa moyenne mobile. On achete quand z < -entry,
    on sort quand z repasse au dessus de 0 (et inversement pour le short)."""
    window = int(window)
    m, sd = close.rolling(window).mean(), close.rolling(window).std()
    z = ((close - m) / sd).values
    pos = np.zeros(len(close))
    cur = 0.0
    for i, zi in enumerate(z):
        if np.isnan(zi):
            pos[i] = 0
            continue
        if cur == 0:
            if zi < -entry:
                cur = 1.0
            elif zi > entry and allow_short:
                cur = -1.0
        elif cur > 0 and zi >= 0:
            cur = 0.0
        elif cur < 0 and zi <= 0:
            cur = 0.0
        pos[i] = cur
    return pd.Series(pos, index=close.index)


def vol_target(pos, close, target=0.15, window=20, max_lev=2.0):
    """Ajuste la taille pour viser une vol annualisee constante (ce que font la plupart des CTA)."""
    realized = close.pct_change().rolling(window).std() * np.sqrt(252)
    scale = (target / realized).clip(upper=max_lev).fillna(0)
    return pos * scale


# registre utilise par l'interface : nom -> (fonction, [(param, defaut), (param, defaut)])
STRATEGIES = {
    "SMA crossover": (sma_cross, [("fast", 50), ("slow", 200)]),
    "TS momentum 12-1": (time_series_momentum, [("lookback", 252), ("skip", 21)]),
    "Mean reversion z-score": (mean_reversion, [("window", 20), ("entry", 2.0)]),
}

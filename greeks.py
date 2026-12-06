"""
greeks.py
Black-Scholes vectorise (numpy) : prix + Greeks du 1er et 2nd ordre.
Tout marche avec des arrays, comme ca je peux calculer une surface entiere d'un coup
pour les graphes 3D.
"""
import numpy as np
from scipy.stats import norm
from scipy.optimize import brentq

# petit epsilon pour eviter les divisions par zero quand T -> 0 ou sigma -> 0
EPS = 1e-10


def _d1_d2(S, K, T, r, sigma, q=0.0):
    S, K, T, sigma = np.asarray(S, float), np.asarray(K, float), np.asarray(T, float), np.asarray(sigma, float)
    T = np.maximum(T, EPS)
    sigma = np.maximum(sigma, EPS)
    sqrtT = np.sqrt(T)
    d1 = (np.log(S / K) + (r - q + 0.5 * sigma ** 2) * T) / (sigma * sqrtT)
    d2 = d1 - sigma * sqrtT
    return d1, d2, sqrtT


def price(S, K, T, r, sigma, kind="call", q=0.0):
    d1, d2, _ = _d1_d2(S, K, T, r, sigma, q)
    T = np.maximum(np.asarray(T, float), EPS)
    if kind == "call":
        return S * np.exp(-q * T) * norm.cdf(d1) - K * np.exp(-r * T) * norm.cdf(d2)
    return K * np.exp(-r * T) * norm.cdf(-d2) - S * np.exp(-q * T) * norm.cdf(-d1)


def greek(name, S, K, T, r, sigma, kind="call", q=0.0):
    """Renvoie le Greek demande. Unites :
    delta, gamma : par 1 unite de spot
    vega  : par 1 point de vol (0.01)
    theta : par jour calendaire
    vanna : d(delta)/d(vol) par point de vol
    charm : d(delta)/dt par jour
    vomma : d(vega)/d(vol) par point de vol
    """
    d1, d2, sqrtT = _d1_d2(S, K, T, r, sigma, q)
    S = np.asarray(S, float)
    T = np.maximum(np.asarray(T, float), EPS)
    sigma = np.maximum(np.asarray(sigma, float), EPS)
    pdf = norm.pdf(d1)
    dq = np.exp(-q * T)

    if name == "delta":
        return dq * norm.cdf(d1) if kind == "call" else dq * (norm.cdf(d1) - 1)
    if name == "gamma":
        # meme gamma pour call et put
        return dq * pdf / (S * sigma * sqrtT)
    if name == "vega":
        return S * dq * pdf * sqrtT / 100
    if name == "theta":
        common = -S * dq * pdf * sigma / (2 * sqrtT)
        if kind == "call":
            th = common - r * K * np.exp(-r * T) * norm.cdf(d2) + q * S * dq * norm.cdf(d1)
        else:
            th = common + r * K * np.exp(-r * T) * norm.cdf(-d2) - q * S * dq * norm.cdf(-d1)
        return th / 365
    if name == "vanna":
        return -dq * pdf * d2 / sigma / 100
    if name == "charm":
        c = -dq * pdf * (2 * (r - q) * T - d2 * sigma * sqrtT) / (2 * T * sigma * sqrtT)
        if kind == "call":
            c = c + q * dq * norm.cdf(d1)
        else:
            c = c - q * dq * norm.cdf(-d1)
        return -c / 365
    if name == "vomma":
        return S * dq * pdf * sqrtT * d1 * d2 / sigma / 1e4
    raise ValueError(f"Greek inconnu : {name}")


GREEKS = ["gamma", "delta", "vega", "theta", "vanna", "charm", "vomma"]


def implied_vol(px, S, K, T, r, kind="call", q=0.0):
    """Vol implicite par Brent. Renvoie nan si le prix est hors bornes d'arbitrage."""
    if T <= 0 or px <= 0:
        return np.nan
    intrinsic = max(0.0, (S - K) if kind == "call" else (K - S))
    if px < intrinsic * np.exp(-r * T) - 1e-6:
        return np.nan
    f = lambda s: float(price(S, K, T, r, s, kind, q)) - px
    try:
        return brentq(f, 1e-4, 5.0, maxiter=200)
    except ValueError:
        return np.nan

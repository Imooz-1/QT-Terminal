"""
backtest.py
Moteur de backtest vectorise.
Regles importantes :
- le signal calcule au close du jour t est execute sur le rendement de t+1 (shift 1)
  -> pas de lookahead
- frais + slippage payes sur le turnover (variation de position)
- metriques calculees separement in-sample / out-of-sample
"""
import numpy as np
import pandas as pd

TRADING_DAYS = 252


def run_backtest(close, target_pos, fee_bps=1.0, slippage_bps=2.0):
    ret = close.pct_change().fillna(0.0)
    pos = target_pos.shift(1).fillna(0.0)          # on trade le lendemain du signal
    turnover = pos.diff().abs().fillna(pos.abs())
    costs = turnover * (fee_bps + slippage_bps) / 1e4
    strat_ret = pos * ret - costs
    out = pd.DataFrame({
        "ret": strat_ret,
        "bench_ret": ret,
        "pos": pos,
        "turnover": turnover,
        "costs": costs,
    })
    out["equity"] = (1 + out["ret"]).cumprod()
    out["bench_equity"] = (1 + out["bench_ret"]).cumprod()
    out["drawdown"] = out["equity"] / out["equity"].cummax() - 1
    out["bench_drawdown"] = out["bench_equity"] / out["bench_equity"].cummax() - 1
    return out


def metrics(ret, pos=None, turnover=None, rf=None):
    """rf : taux sans risque JOURNALIER (serie). Le Sharpe et le Sortino sont calcules sur le rendement
    en exces du taux sans risque (avant je l'oubliais, ce qui gonflait les Sharpe quand les taux sont hauts)."""
    ret = ret.dropna()
    if len(ret) < 2 or ret.std() == 0:
        return {}
    rfa = rf.reindex(ret.index).fillna(0.0) if rf is not None else 0.0
    exc = ret - rfa
    eq = (1 + ret).cumprod()
    years = len(ret) / TRADING_DAYS
    cagr = eq.iloc[-1] ** (1 / years) - 1
    vol = ret.std() * np.sqrt(TRADING_DAYS)
    sharpe = exc.mean() / exc.std() * np.sqrt(TRADING_DAYS)
    downside = exc[exc < 0].std() * np.sqrt(TRADING_DAYS)
    sortino = exc.mean() * TRADING_DAYS / downside if downside > 0 else np.nan
    mdd = (eq / eq.cummax() - 1).min()
    m = {
        "CAGR": cagr,
        "Vol": vol,
        "Sharpe": sharpe,
        "Sortino": sortino,
        "Max DD": mdd,
        "Calmar": cagr / abs(mdd) if mdd < 0 else np.nan,
        "Hit rate": (ret[ret != 0] > 0).mean(),
        "Skew": ret.skew(),
    }
    if pos is not None:
        m["Exposure"] = (pos.loc[ret.index] != 0).mean()
    if turnover is not None:
        m["Turnover/an"] = turnover.loc[ret.index].sum() / years
    return m


def split_metrics(bt, oos_start, rf=None):
    """Metriques strat + benchmark, sur in-sample, out-of-sample et total."""
    oos_start = pd.Timestamp(oos_start)
    res = {}
    for label, mask in (("In-sample", bt.index < oos_start),
                        ("Out-of-sample", bt.index >= oos_start),
                        ("Total", np.ones(len(bt), bool))):
        sub = bt[mask]
        res[f"Strat {label}"] = metrics(sub["ret"], sub["pos"], sub["turnover"], rf=rf)
        res[f"B&H {label}"] = metrics(sub["bench_ret"], rf=rf)
    return pd.DataFrame(res)


def rolling_sharpe(ret, window=126):
    return ret.rolling(window).mean() / ret.rolling(window).std() * np.sqrt(TRADING_DAYS)

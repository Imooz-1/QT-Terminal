"""
view_backtest.py
Ecran BACKTEST : strategies mono-actif, frais, in-sample / out-of-sample, robustesse.
"""
import datetime as dt

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from dash import dcc, html, Input, Output, State, callback, ctx
from dash.exceptions import PreventUpdate

from theme import (BG, GRID, PANEL, PANEL_SOLID, ACCENT, CYAN, RED, GREEN, TXT, MUTED, FONT, PALETTE, SCALE,
                   base_layout, scene, empty_fig, radio, num, badge, kpi, _table, fmt_metric, usd, fdate, money, MOIS)
from data import get_prices, rf_daily
from strategies import STRATEGIES, vol_target
from backtest import run_backtest, split_metrics, rolling_sharpe, metrics

KEY = "bt"

bt_tab = [
    html.Div(className="ctrl", children=[
        html.Span([html.Span("Strategie", className="lbl"), radio("b-strat", list(STRATEGIES), "SMA crossover")]),
    ]),
    html.Div(className="ctrl", children=[
        html.Span(id="b-p1-lbl", className="lbl"), dcc.Input(id="b-p1", type="number", value=50, style={"width": "70px"}),
        html.Span(id="b-p2-lbl", className="lbl"), dcc.Input(id="b-p2", type="number", value=200, style={"width": "70px"}),
        html.Span("Frais bps", className="lbl"), dcc.Input(id="b-fee", type="number", value=1, style={"width": "60px"}),
        html.Span("Slippage bps", className="lbl"), dcc.Input(id="b-slip", type="number", value=2, style={"width": "60px"}),
        html.Span("OOS depuis", className="lbl"), dcc.Input(id="b-oos", type="text", value="2021-01-01", style={"width": "115px"}),
        dcc.Checklist(id="b-opts", options=["Short autorise", "Vol target 15%"], value=[], inline=True, className="radio"),
        html.Button("RUN", id="b-run"),
    ]),
    dcc.Loading(color=ACCENT, children=[
        html.Div(style={"display": "grid", "gridTemplateColumns": "3fr 1.3fr", "gap": "8px"}, children=[
            dcc.Graph(figure=empty_fig(), id="b-fig", style={"height": "720px"}, config={"displaylogo": False}),
            html.Div([
                html.Div(id="b-table", className="panel"),
                dcc.Graph(figure=empty_fig(), id="b-heat", style={"height": "380px", "marginTop": "8px"}, config={"displaylogo": False}),
            ]),
        ]),
    ]),
    html.Div("Signal au close t, execution sur le rendement t+1 (pas de lookahead). Sharpe calcule en exces du taux sans "
             "risque (T-bill 3 mois). La heatmap montre le Sharpe in-sample autour des parametres : une strat robuste a une "
             "zone large, pas un pic isole.", className="note"),
]


def layout():
    return bt_tab


@callback(Output("b-p1-lbl", "children"), Output("b-p2-lbl", "children"),
              Output("b-p1", "value"), Output("b-p2", "value"), Input("b-strat", "value"))
def strat_params(name):
    (_, params) = STRATEGIES[name]
    return params[0][0], params[1][0], params[0][1], params[1][1]


def _positions(name, close, p1, p2, short, vt):
    fn, params = STRATEGIES[name]
    pos = fn(close, **{params[0][0]: p1, params[1][0]: p2}, allow_short=short)
    if vt:
        pos = vol_target(pos, close)
    return pos



@callback(Output("b-fig", "figure"), Output("b-table", "children"), Output("b-heat", "figure"),
              Input("b-run", "n_clicks"), Input("ticker", "data"),
              State("b-strat", "value"), State("b-p1", "value"), State("b-p2", "value"),
              State("b-fee", "value"), State("b-slip", "value"), State("b-oos", "value"), State("b-opts", "value"))
def backtest(_, ticker, name, p1, p2, fee, slip, oos, opts):
    df, src = get_prices(ticker)
    close = df["Close"]
    short, vt = "Short autorise" in (opts or []), "Vol target 15%" in (opts or [])
    try:
        oos_ts = pd.Timestamp(oos)
    except Exception:
        oos_ts = close.index[int(len(close) * 0.7)]
    pos = _positions(name, close, p1, p2, short, vt)
    bt = run_backtest(close, pos, fee or 0, slip or 0)
    rf, rf_src = rf_daily(close.index)

    fig = make_subplots(rows=4, cols=1, shared_xaxes=True, row_heights=[0.45, 0.18, 0.17, 0.2], vertical_spacing=0.03,
                        subplot_titles=("Equity (log)", "Drawdown", "Sharpe glissant 6 mois", "Position"))
    fig.add_trace(go.Scatter(x=bt.index, y=bt["equity"], line=dict(color=ACCENT, width=1.8), name="Strategie"), 1, 1)
    fig.add_trace(go.Scatter(x=bt.index, y=bt["bench_equity"], line=dict(color=MUTED, width=1.2), name="Buy & Hold"), 1, 1)
    fig.add_trace(go.Scatter(x=bt.index, y=bt["drawdown"], fill="tozeroy", line=dict(color=RED, width=1),
                             fillcolor="rgba(255,77,94,0.15)", name="DD strat"), 2, 1)
    fig.add_trace(go.Scatter(x=bt.index, y=bt["bench_drawdown"], line=dict(color=MUTED, width=1, dash="dot"),
                             name="DD B&H"), 2, 1)
    fig.add_trace(go.Scatter(x=bt.index, y=rolling_sharpe(bt["ret"]), line=dict(color=CYAN, width=1.2),
                             name="Sharpe 126j"), 3, 1)
    fig.add_trace(go.Scatter(x=bt.index, y=bt["pos"], line=dict(color=GREEN, width=1), fill="tozeroy",
                             fillcolor="rgba(41,211,145,0.1)", name="Position"), 4, 1)
    fig.update_yaxes(type="log", row=1, col=1)
    fig.update_yaxes(tickformat=".0%", row=2, col=1)
    fig.add_vrect(x0=oos_ts, x1=bt.index[-1], fillcolor="rgba(169,112,255,0.07)", line_width=0)
    fig.add_annotation(x=oos_ts, y=0.985, yref="paper", text=" OUT-OF-SAMPLE >", showarrow=False,
                       xanchor="left", yanchor="top", font=dict(color=ACCENT, size=11))
    for a in fig.layout.annotations:
        if a.text in ("Equity (log)", "Drawdown", "Sharpe glissant 6 mois", "Position"):
            a.font = dict(color=MUTED, size=11)
    base_layout(fig, title=f"{ticker}  |  {name}  ({p1}, {p2})  frais {fee}+{slip} bps" +
                ("  |  DONNEES SYNTHETIQUES" if src == "SYNTH" else ""))
    fig.update_layout(margin=dict(t=95), legend=dict(y=1.09))

    # tableau de metriques
    m = split_metrics(bt, oos_ts, rf=rf)
    cols = ["Strat In-sample", "Strat Out-of-sample", "B&H Out-of-sample", "Strat Total"]
    heads = ["", "Strat IS", "Strat OOS", "B&H OOS", "Strat total"]
    rows = [html.Tr([html.Th(h) for h in heads])]
    for k in m.index:
        cells = [html.Td(k)]
        for ccol in cols:
            v = m.loc[k, ccol] if ccol in m.columns else np.nan
            style = {}
            if k == "Sharpe" and pd.notna(v):
                style = {"color": GREEN if v > 0.5 else (RED if v < 0 else TXT)}
            cells.append(html.Td(fmt_metric(k, v), style=style))
        rows.append(html.Tr(cells))
    table = [html.Div("METRIQUES", className="lbl", style={"color": ACCENT}), html.Table(rows, className="m"),
             html.Div(f"Couts totaux payes : {bt['costs'].sum():.2%} du capital  |  taux sans risque : {rf_src}",
                      className="note", style={"marginTop": "6px"})]

    # heatmap de robustesse (Sharpe in-sample sur une grille de parametres)
    _, params = STRATEGIES[name]
    g1 = np.unique(np.round(np.linspace(max(1, p1 * 0.4), p1 * 1.8, 9), 2))
    g2 = np.unique(np.round(np.linspace(max(0.5, p2 * 0.4), p2 * 1.8, 9), 2))
    is_mask = close.index < oos_ts
    H = np.full((len(g2), len(g1)), np.nan)
    for j, a in enumerate(g1):
        for i, b in enumerate(g2):
            if name == "SMA crossover" and a >= b:
                continue
            bt_ij = run_backtest(close, _positions(name, close, a, b, short, vt), fee or 0, slip or 0)
            mm = metrics(bt_ij["ret"][is_mask], rf=rf)
            H[i, j] = mm.get("Sharpe", np.nan)
    heat = go.Figure(go.Heatmap(x=g1, y=g2, z=H, colorscale=[[0, RED], [0.5, PANEL_SOLID], [1, GREEN]], zmid=0,
                                colorbar=dict(thickness=8), hovertemplate="%{x}, %{y}: Sharpe %{z:.2f}<extra></extra>"))
    heat.add_trace(go.Scatter(x=[p1], y=[p2], mode="markers", marker=dict(symbol="x", size=12, color=ACCENT),
                              showlegend=False))
    base_layout(heat, title="Robustesse : Sharpe IS")
    heat.update_xaxes(title=params[0][0])
    heat.update_yaxes(title=params[1][0])
    heat.update_layout(hovermode="closest")
    return fig, table, heat

"""
view_market.py
Ecran MARKET : cotations live, intraday 1 minute avec VWAP, historique daily et KPIs.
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
from data import get_prices, get_intraday

KEY = "market"

market_tab = [
    html.Div(id="kpis", className="panel", style={"marginBottom": "8px"}),
    dcc.Graph(figure=empty_fig(), id="intraday-fig", style={"height": "360px"}, config={"displaylogo": False}),
    dcc.Graph(figure=empty_fig(), id="market-fig", style={"marginTop": "8px"}, config={"displaylogo": False}),
]


def layout():
    return market_tab


@callback(Output("market-fig", "figure"), Output("src-badge", "children"),
              Input("ticker", "data"), Input("slow-tick", "n_intervals"))
def market(ticker, _):
    df, src = get_prices(ticker)
    c = df["Close"]
    r = c.pct_change()
    view = df.iloc[-756:]  # 3 ans affiches
    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, row_heights=[0.6, 0.18, 0.22], vertical_spacing=0.03)
    fig.add_trace(go.Candlestick(x=view.index, open=view["Open"], high=view["High"], low=view["Low"], close=view["Close"],
                                 increasing_line_color=GREEN, decreasing_line_color=RED, name=ticker), 1, 1)
    for w, col in ((50, CYAN), (200, ACCENT)):
        fig.add_trace(go.Scatter(x=view.index, y=c.rolling(w).mean().loc[view.index], line=dict(color=col, width=1.2),
                                 name=f"SMA {w}"), 1, 1)
    fig.add_trace(go.Bar(x=view.index, y=view["Volume"], marker_color=MUTED, name="Volume"), 2, 1)
    rv = (r.rolling(20).std() * np.sqrt(252)).loc[view.index]
    fig.add_trace(go.Scatter(x=view.index, y=rv, line=dict(color=RED, width=1.2), fill="tozeroy",
                             fillcolor="rgba(255,77,94,0.1)", name="Vol realisee 20j"), 3, 1)
    fig.update_layout(xaxis_rangeslider_visible=False)
    fig.update_yaxes(tickformat=".0%", row=3, col=1)
    base_layout(fig, 720, f"{ticker}  |  daily : prix, volume, vol realisee")
    fig.update_layout(margin=dict(t=70), legend=dict(y=1.07), uirevision=ticker)   # garde le zoom au refresh
    return fig, badge(src)



@callback(Output("intraday-fig", "figure"), Output("kpis", "children"),
              Input("ticker", "data"), Input("live-tick", "n_intervals"))
def live_market(ticker, _):
    df, src = get_prices(ticker)
    c = df["Close"]
    r = c.pct_change()
    intra, isrc = get_intraday(ticker)
    prev_close = float(c.iloc[-2]) if (intra is not None and len(intra) and c.index[-1].date() == intra.index[-1].date()) else float(c.iloc[-1])
    last = float(intra["Close"].iloc[-1]) if intra is not None and len(intra) else float(c.iloc[-1])
    if isrc == "SYNTH":   # en mode dev on recale l'intraday simule sur le dernier close
        intra = intra * 1.0
        k = float(c.iloc[-1]) / float(intra["Close"].iloc[0])
        intra[["Open", "High", "Low", "Close"]] *= k
        prev_close = float(c.iloc[-1])
        last = float(intra["Close"].iloc[-1])
    chg = last / prev_close - 1
    col = GREEN if chg >= 0 else RED

    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.78, 0.22], vertical_spacing=0.02)
    if intra is not None and len(intra):
        tp = (intra["High"] + intra["Low"] + intra["Close"]) / 3
        vwap = (tp * intra["Volume"]).cumsum() / intra["Volume"].cumsum().replace(0, np.nan)
        fig.add_trace(go.Candlestick(x=intra.index, open=intra["Open"], high=intra["High"], low=intra["Low"],
                                     close=intra["Close"], increasing_line_color=GREEN, decreasing_line_color=RED,
                                     name="1 min"), 1, 1)
        fig.add_trace(go.Scatter(x=intra.index, y=vwap, line=dict(color=ACCENT, width=1.5), name="VWAP"), 1, 1)
        fig.add_hline(y=prev_close, line=dict(color=MUTED, dash="dot"), annotation_text="cloture veille", row=1, col=1)
        fig.add_hline(y=last, line=dict(color=col, width=1), annotation_text=f"{last:,.2f}",
                      annotation_font_color=col, row=1, col=1)
        fig.add_trace(go.Bar(x=intra.index, y=intra["Volume"], marker_color=MUTED, name="Volume"), 2, 1)
        title = f"{ticker}  |  intraday 1 min  |  maj {dt.datetime.now():%H:%M:%S}"
    else:
        title = f"{ticker}  |  intraday indisponible (Yahoo hors ligne)"
    fig.update_layout(xaxis_rangeslider_visible=False, showlegend=False)
    base_layout(fig, title=title + ("  |  SYNTH" if isrc == "SYNTH" else ""))
    fig.update_layout(uirevision=ticker)

    rv = r.rolling(20).std().iloc[-1] * np.sqrt(252)
    y1 = last / c.iloc[-253] - 1 if len(c) > 253 else np.nan
    hi = float(intra["High"].max()) if intra is not None and len(intra) else np.nan
    lo = float(intra["Low"].min()) if intra is not None and len(intra) else np.nan
    kpis = [kpi("Last", f"{last:,.2f}", ACCENT),
            kpi("Jour", f"{chg:+.2%}", col),
            kpi("Range jour", f"{lo:,.2f} - {hi:,.2f}"),
            kpi("1Y", f"{y1:+.2%}", GREEN if y1 >= 0 else RED),
            kpi("Vol 20j", f"{rv:.1%}"),
            kpi("Vol 1an", f"{r.iloc[-252:].std()*np.sqrt(252):.1%}"),
            kpi("Max DD 3 ans", f"{(c.iloc[-756:]/c.iloc[-756:].cummax()-1).min():.1%}", RED)]
    return fig, kpis



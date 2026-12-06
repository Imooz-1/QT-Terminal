"""
view_greeks.py
Ecran GREEKS 3D : surfaces des Greeks Black-Scholes en spot x maturite ou spot x vol.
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
import greeks as gk
from data import RISK_FREE

KEY = "greeks"

greeks_tab = [
    html.Div(className="ctrl", children=[
        html.Span([html.Span("Greek", className="lbl"), radio("g-name", [g.upper() for g in gk.GREEKS], "GAMMA")]),
        html.Span([html.Span("Type", className="lbl"), radio("g-kind", ["call", "put"], "call")]),
        html.Span([html.Span("Axes", className="lbl"), radio("g-axes", ["Spot x Maturite", "Spot x Vol"], "Spot x Maturite")]),
    ]),
    html.Div(className="ctrl", children=[
        html.Span("Vol", className="lbl"),
        html.Div(dcc.Slider(id="g-vol", min=0.05, max=0.8, step=0.01, value=0.2,
                            marks={v: f"{int(v*100)}%" for v in [0.05, 0.2, 0.4, 0.6, 0.8]}), style={"width": "300px"}),
        html.Span("Maturite (axe Spot x Vol)", className="lbl"),
        html.Div(dcc.Slider(id="g-T", min=0.02, max=2, step=0.01, value=0.25,
                            marks={0.02: "1w", 0.25: "3m", 1: "1y", 2: "2y"}), style={"width": "300px"}),
    ]),
    html.Div(style={"display": "grid", "gridTemplateColumns": "3fr 2fr", "gap": "8px"}, children=[
        dcc.Graph(figure=empty_fig(), id="g-surface", style={"height": "640px"}, config={"displaylogo": False}),
        dcc.Graph(figure=empty_fig(), id="g-slices", style={"height": "640px"}, config={"displaylogo": False}),
    ]),
    html.Div("Strike normalise K = 100, r = 4%. Le gamma explose ATM proche de l'expiration : "
             "c'est le pin risk que les market makers doivent hedger.", className="note"),
]


def layout():
    return greeks_tab


@callback(Output("g-surface", "figure"), Output("g-slices", "figure"),
              Input("g-name", "value"), Input("g-kind", "value"), Input("g-axes", "value"),
              Input("g-vol", "value"), Input("g-T", "value"))
def greek_surface(name, kind, axes, vol, T0):
    name = name.lower()
    K = 100.0
    S = np.linspace(60, 140, 90)
    if axes == "Spot x Maturite":
        Y = np.linspace(0.01, 1.0, 80)
        SS, YY = np.meshgrid(S, Y)
        Z = gk.greek(name, SS, K, YY, RISK_FREE, vol, kind)
        ylab, ydisp = "Maturite (jours)", YY * 365
    else:
        Y = np.linspace(0.05, 0.8, 80)
        SS, YY = np.meshgrid(S, Y)
        Z = gk.greek(name, SS, K, T0, RISK_FREE, YY, kind)
        ylab, ydisp = "Vol implicite", YY
    # on coupe les valeurs extremes pour que la surface reste lisible
    lo, hi = np.nanpercentile(Z, 1), np.nanpercentile(Z, 99.5)
    Zc = np.clip(Z, lo, hi)
    surf = go.Figure(go.Surface(x=SS, y=ydisp, z=Zc, colorscale=SCALE, showscale=True,
                                contours=dict(z=dict(show=True, usecolormap=True, project_z=True, width=1)),
                                colorbar=dict(thickness=10, tickfont=dict(color=MUTED)),
                                lighting=dict(ambient=0.55, diffuse=0.8, specular=0.25, roughness=0.6)))
    base_layout(surf, title=f"{name.upper()} {kind}  |  {axes}  (vol {vol:.0%})")
    surf.update_layout(scene=scene("Spot", ylab, name), hovermode=False, margin=dict(l=0, r=0, t=40, b=0))

    # coupes 2D
    sl = go.Figure()
    cols = [RED, ACCENT, CYAN, GREEN, "#ffe066"]
    if axes == "Spot x Maturite":
        for days, col in zip([7, 30, 90, 180, 365], cols):
            sl.add_trace(go.Scatter(x=S, y=gk.greek(name, S, K, days / 365, RISK_FREE, vol, kind),
                                    name=f"{days}j", line=dict(color=col, width=2)))
    else:
        for v, col in zip([0.1, 0.2, 0.3, 0.5, 0.8], cols):
            sl.add_trace(go.Scatter(x=S, y=gk.greek(name, S, K, T0, RISK_FREE, v, kind),
                                    name=f"vol {v:.0%}", line=dict(color=col, width=2)))
    sl.add_vline(x=K, line=dict(color=MUTED, dash="dot"))
    base_layout(sl, title=f"Coupes de {name.upper()} vs spot")
    sl.update_xaxes(title="Spot")
    return surf, sl



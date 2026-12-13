"""
view_vol.py
Ecran VOL SURFACE / GEX : surface de vol implicite reelle, smiles, gamma exposure des dealers.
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
from scipy.interpolate import griddata
import greeks as gk
from data import get_option_chain, RISK_FREE

KEY = "vol"

vol_tab = [
    html.Div(className="ctrl", children=[
        html.Button("CHARGER LA CHAINE", id="v-load"),
        dcc.Checklist(id="v-auto", options=["Auto-refresh 5 min"], value=[], className="radio"),
        dcc.Interval(id="v-tick", interval=300_000),
        html.Span(id="v-status", className="note"),
    ]),
    dcc.Loading(color=ACCENT, children=html.Div(style={"display": "grid", "gridTemplateColumns": "1fr 1fr", "gap": "8px"}, children=[
        dcc.Graph(figure=empty_fig(), id="v-surface", style={"height": "560px"}, config={"displaylogo": False}),
        html.Div([
            dcc.Graph(figure=empty_fig(), id="v-gex", style={"height": "280px"}, config={"displaylogo": False}),
            dcc.Graph(figure=empty_fig(), id="v-profile", style={"height": "280px"}, config={"displaylogo": False}),
        ]),
    ])),
    dcc.Graph(figure=empty_fig(), id="v-smiles", style={"height": "320px"}, config={"displaylogo": False}),
    html.Div("GEX = gamma x OI x 100 x S^2 x 1%, convention naive : dealers long les calls, short les puts. "
             "Gamma flip = niveau de spot ou le GEX total change de signe.", className="note"),
]


def layout():
    return vol_tab


@callback(Output("v-surface", "figure"), Output("v-gex", "figure"), Output("v-profile", "figure"),
              Output("v-smiles", "figure"), Output("v-status", "children"),
              Input("v-load", "n_clicks"), Input("v-tick", "n_intervals"), State("ticker", "data"), State("v-auto", "value"))
def vol_surface(_, __, ticker, auto):
    from dash import ctx
    if ctx.triggered_id == "v-tick" and not auto:
        raise PreventUpdate
    chain, spot, src = get_option_chain(ticker)
    chain = chain.copy()
    chain["m"] = chain["strike"] / spot
    # surface : on garde les options OTM (puts sous le spot, calls au dessus), c'est la convention de marche
    otm = chain[((chain["type"] == "put") & (chain["m"] < 1)) | ((chain["type"] == "call") & (chain["m"] >= 1))]
    gm = np.linspace(max(0.75, otm["m"].min()), min(1.25, otm["m"].max()), 60)
    gt = np.linspace(otm["T"].min(), otm["T"].max(), 40)
    MM, TT = np.meshgrid(gm, gt)
    pts = otm[["m", "T"]].values
    Z = griddata(pts, otm["iv"].values, (MM, TT), method="linear")
    Zn = griddata(pts, otm["iv"].values, (MM, TT), method="nearest")
    Z = np.where(np.isnan(Z), Zn, Z)
    surf = go.Figure(go.Surface(x=MM, y=TT * 365, z=Z, colorscale=SCALE,
                                contours=dict(z=dict(show=True, usecolormap=True, project_z=True)),
                                colorbar=dict(thickness=10, tickformat=".0%")))
    surf.add_trace(go.Scatter3d(x=otm["m"], y=otm["T"] * 365, z=otm["iv"], mode="markers",
                                marker=dict(size=2, color=TXT), name="quotes"))
    base_layout(surf, title=f"{ticker}  |  surface de vol implicite (OTM)")
    surf.update_layout(scene=scene("K / S", "Maturite (jours)", "IV"), hovermode=False,
                       margin=dict(l=0, r=0, t=40, b=0), showlegend=False)
    surf.update_layout(scene_zaxis_tickformat=".0%")

    # GEX par strike
    sign = np.where(chain["type"] == "call", 1.0, -1.0)
    g = gk.greek("gamma", spot, chain["strike"].values, chain["T"].values, RISK_FREE, chain["iv"].values)
    chain["gex"] = sign * g * chain["oi"].values * 100 * spot ** 2 * 0.01
    by_k = chain.groupby("strike")["gex"].sum()
    by_k = by_k[(by_k.index > 0.85 * spot) & (by_k.index < 1.15 * spot)]
    gex = go.Figure(go.Bar(x=by_k.index, y=by_k.values / 1e6,
                           marker_color=np.where(by_k.values >= 0, GREEN, RED)))
    gex.add_vline(x=spot, line=dict(color=ACCENT, dash="dot"), annotation_text="spot")
    base_layout(gex, title=f"Gamma exposure par strike (M$ / 1% move)  total {by_k.sum()/1e9:+.2f} Md$")

    # profil GEX vs spot -> gamma flip
    grid = np.linspace(0.85 * spot, 1.15 * spot, 80)
    prof = np.array([np.sum(sign * gk.greek("gamma", s, chain["strike"].values, chain["T"].values, RISK_FREE,
                                            chain["iv"].values) * chain["oi"].values * 100 * s ** 2 * 0.01)
                     for s in grid])
    pr = go.Figure(go.Scatter(x=grid, y=prof / 1e9, line=dict(color=CYAN, width=2), fill="tozeroy",
                              fillcolor="rgba(46,196,255,0.08)"))
    pr.add_vline(x=spot, line=dict(color=ACCENT, dash="dot"))
    flip_txt = ""
    cross = np.where(np.diff(np.sign(prof)) != 0)[0]
    if len(cross):
        i = cross[np.argmin(np.abs(grid[cross] - spot))]
        flip = grid[i] - prof[i] * (grid[i + 1] - grid[i]) / (prof[i + 1] - prof[i])
        pr.add_vline(x=flip, line=dict(color=RED, dash="dash"), annotation_text=f"flip {flip:.1f}")
        flip_txt = f"  gamma flip ~ {flip:.2f}"
    base_layout(pr, title="Profil GEX total vs spot (Md$)" + flip_txt)

    # smiles par maturite
    sm = go.Figure()
    exps = sorted(otm["T"].unique())
    for i, T in enumerate(exps):
        sub = otm[otm["T"] == T].sort_values("m")
        col = PALETTE[i % len(PALETTE)]
        sm.add_trace(go.Scatter(x=sub["m"], y=sub["iv"], mode="lines+markers", marker=dict(size=3),
                                line=dict(color=col, width=1.5), name=f"{T*365:.0f}j"))
    base_layout(sm, title="Smiles par maturite")
    sm.update_yaxes(tickformat=".0%")
    sm.update_xaxes(title="K / S")

    status = f"{ticker}  spot {spot:.2f}  |  {len(chain)} options  |  source {src}  |  maj {dt.datetime.now():%H:%M:%S}"
    surf.update_layout(uirevision=ticker)
    if src == "SYNTH":
        status += "  (yfinance indisponible : chaine synthetique)"
    return surf, gex, pr, sm, status



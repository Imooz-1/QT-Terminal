"""
app.py
QT Terminal : le point d'entree. Lancer avec :  python app.py
puis ouvrir http://127.0.0.1:8050 (ou utiliser desktop.py pour la version fenetre / .exe).

L'appli est construite par modules : chaque ecran est un fichier view_*.py avec son layout et ses callbacks.
app.py charge les ecrans presents dans le dossier, construit la barre laterale et la barre du haut.
Ajouter un ecran = ajouter un fichier view_xxx.py (+ une ligne dans ui.VIEWS).
"""
import datetime as dt
import importlib

from dash import Dash, dcc, html, Input, Output, State, callback, ctx
from dash.exceptions import PreventUpdate

from theme import BG, GRID, PANEL, ACCENT, TXT, MUTED, GREEN, RED, FONT, CSS, FX_JS, LOGO
import ui
from data import get_quotes, market_status, QUOTES

# ---------------------------------------------------------------- ecrans disponibles
MODULES = {"market": "view_market", "greeks": "view_greeks", "vol": "view_vol", "voldesk": "view_voldesk",
           "struct": "view_struct", "desk": "view_desk", "algo": "view_algo", "bt": "view_backtest"}
VIEWS = []
for key, _, _, _ in ui.VIEWS:
    try:
        VIEWS.append((key, importlib.import_module(MODULES[key])))
    except ModuleNotFoundError as e:
        if e.name != MODULES[key]:      # une vraie erreur d'import dans le module : on ne la cache pas
            raise
KEYS = [k for k, _ in VIEWS]

# options : tutoriel, palette Ctrl+K et autocompletion (si les fichiers sont la)
try:
    import ui_extras
    from tickers import CATALOG, POPULAR
except ModuleNotFoundError:
    ui_extras = None
try:
    from tour import tour_js
except ModuleNotFoundError:
    tour_js = None

# ---------------------------------------------------------------- application
app = Dash(__name__, title="QT Terminal", suppress_callback_exceptions=True)
UI_CSS = ui.css({"ACCENT": ACCENT, "BG": BG, "PANEL": PANEL, "GRID": GRID, "TXT": TXT, "MUTED": MUTED, "FONT": FONT})
scripts = FX_JS
if tour_js:
    scripts += tour_js(ACCENT)
if ui_extras:
    scripts += ui_extras.autocomplete_js(CATALOG, POPULAR) + ui_extras.palette_js(KEYS)
    ui_extras.register_routes(app.server)
app.index_string = (app.index_string.replace("</head>", f"<style>{CSS}{UI_CSS}</style></head>")
                    .replace("{%favicon%}", f'<link rel="icon" href="{LOGO}">')
                    .replace("</body>", scripts + "</body>"))

search = []
if ui_extras:
    search = [html.Div(id="cmd-btn", className="search-pill", children=[
        ui.icon("search", 15), html.Span("Rechercher, aller a...", style={"flex": 1}), html.Span("Ctrl K", className="kbd")])]

app.layout = html.Div(className="shell", children=[
    dcc.Store(id="ticker", data="SPY"),
    dcc.Interval(id="clock-tick", interval=1000),
    dcc.Interval(id="live-tick", interval=10_000),
    dcc.Interval(id="slow-tick", interval=60_000),
    dcc.Store(id="last-quotes"),
    html.Div(className="topbar", children=[
        html.Img(src=LOGO, style={"height": "34px", "width": "34px", "borderRadius": "50%", "objectFit": "cover",
                                  "border": f"1px solid {ACCENT}", "boxShadow": "0 0 14px rgba(169,112,255,.35)"}),
        html.Span("QT//TERMINAL", className="logo"),
        *search,
        dcc.Input(id="ticker-in", value="SPY", debounce=True, placeholder="Ticker ou nom", autoComplete="off",
                  style={"width": "150px", "textTransform": "uppercase", "height": "34px"}),
        html.Button("LOAD", id="ticker-btn", style={"height": "34px"}),
        html.Span(id="src-badge"),
        html.Span(style={"flex": 1}),
        html.Span(id="live-status", style={"fontSize": "12px"}),
        html.Span(id="clock", className="mono", style={"color": MUTED, "fontSize": "12px"}),
    ]),
    html.Div(className="body", children=[
        ui.sidebar(KEYS, tour=tour_js is not None),
        html.Div(className="main", id="main", children=[
            html.Div(id="tape", className="tape"),
            html.Div(id="view-header", className="view-header", children=ui.view_header(KEYS[0], KEYS)),
            dcc.Tabs(id="tabs", value=KEYS[0], parent_style={"background": "transparent"}, children=[
                dcc.Tab(value=k, label=k, className="tab-hidden", selected_className="tab-hidden",
                        children=html.Div(mod.layout(), className="view"))
                for k, mod in VIEWS
            ]),
        ]),
    ]),
])


# ---------------------------------------------------------------- navigation
@callback(Output("tabs", "value"), [Input(f"nav-{k}", "n_clicks") for k in KEYS], prevent_initial_call=True)
def nav(*_):
    if not ctx.triggered_id:
        raise PreventUpdate
    return ctx.triggered_id.replace("nav-", "")


@callback([Output(f"nav-{k}", "className") for k in KEYS] + [Output("view-header", "children")], Input("tabs", "value"))
def nav_state(view):
    return [("nav-item active" if k == view else "nav-item") for k in KEYS] + [ui.view_header(view, KEYS)]


# ---------------------------------------------------------------- barre du haut : horloge, ticker, bandeau live
@callback(Output("clock", "children"), Input("clock-tick", "n_intervals"))
def tick(_):
    return dt.datetime.now().strftime("%a %d %b %Y  %H:%M:%S")


@callback(Output("ticker", "data"), Input("ticker-btn", "n_clicks"), Input("ticker-in", "value"))
def set_ticker(_, val):
    return (val or "SPY").upper().strip()



@callback(Output("tape", "children"), Output("live-status", "children"), Output("last-quotes", "data"),
              Input("live-tick", "n_intervals"), State("last-quotes", "data"))
def tape(_, prev):
    q, src = get_quotes()
    status, now_ny = market_status()
    prev = prev or {}
    items = []
    for t, name in QUOTES:
        if t not in q:
            continue
        px, chg = q[t]
        col = GREEN if chg >= 0 else RED
        flash = ""
        if t in prev and px != prev[t]:
            flash = "flashup" if px > prev[t] else "flashdn"
        fmt = f"{px:,.4f}" if t.endswith("=X") else (f"{px:,.0f}" if px > 10000 else f"{px:,.2f}")
        items.append(html.Span([html.Span(name, className="n"), html.Span(fmt, className="p"),
                                html.Span(f"{chg:+.2%}", style={"color": col})],
                               className="q " + flash, key=f"{t}-{px}"))
    if not items:
        items = [html.Span("Pas de cotations : Yahoo injoignable", style={"color": RED})]
    if src == "CONNEXION...":
        items = [html.Span("Connexion a Yahoo Finance...", style={"color": MUTED})]
    live = src in ("LIVE", "SYNTH")
    st_col = GREEN if status == "OUVERT" else (ACCENT if status in ("PRE-MARKET", "AFTER-HOURS") else MUTED)
    stat = html.Span([
        html.Span(className="dot " + ("live" if live else "off")),
        html.Span(("LIVE" if src == "LIVE" else ("LIVE (SYNTH)" if src == "SYNTH" else "OFFLINE")) + "  ",
                  style={"color": GREEN if live else RED}),
        html.Span(f"NYSE {status} ", style={"color": st_col}),
        html.Span(f"{now_ny:%H:%M} NY  ", style={"color": MUTED}),
    ])
    return items, stat, {t: v[0] for t, v in q.items()}




if __name__ == "__main__":
    app.run(debug=False, port=8050)

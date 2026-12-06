"""
ui.py
L'habillage "logiciel" du terminal :
- barre laterale avec icones (s'ouvre au survol), indicateur anime sur l'ecran actif
- en-tete de chaque ecran (titre + description + raccourci)
- transitions entre ecrans
(la palette Ctrl+K et l'autocompletion sont dans ui_extras.py)
"""
from urllib.parse import quote

from dash import html

VIEWS = [
    # cle, label, description, icone
    ("market", "Market", "Cotations live, intraday 1 min et historique", "market"),
    ("greeks", "Greeks 3D", "Le risque d'une option en spot, temps et vol", "cube"),
    ("vol", "Vol surface / GEX", "Surface de vol implicite et gamma des dealers", "wave"),
    ("voldesk", "Vol Desk", "Prime de volatilite, structure par terme, chocs de vol", "pulse"),
    ("struct", "Structuring Lab", "Autocall Phoenix, Heston calibre, Greeks", "layers"),
    ("desk", "Desk hedging", "La banque vend l'autocall et le couvre sur l'historique reel", "shield"),
    ("algo", "Algo live", "Algo systematique et compte paper", "cpu"),
    ("bt", "Backtest", "Strategies, in-sample / out-of-sample, robustesse", "rewind"),
]

ICONS = {
    "market": '<path d="M3 17l5-5 4 4 8-8"/><path d="M14 8h6v6"/>',
    "cube": '<path d="M12 2l9 5v10l-9 5-9-5V7z"/><path d="M12 22V12"/><path d="M21 7l-9 5-9-5"/>',
    "wave": '<path d="M2 18c2.5-5 4.5-5 7 0s4.5 5 7 0 4-5 6-3"/><path d="M2 11c2.5-5 4.5-5 7 0s4.5 5 7 0 4-5 6-3"/>',
    "layers": '<path d="M12 2l10 5-10 5L2 7z"/><path d="M2 12l10 5 10-5"/><path d="M2 17l10 5 10-5"/>',
    "cpu": '<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/>',
    "rewind": '<path d="M3 12a9 9 0 1 0 3-6.7"/><path d="M3 4v5h5"/><path d="M12 7v5l3 3"/>',
    "pulse": '<path d="M2 12h4l2.5-6 4 13 3-9 2 4h4.5"/>',
    "shield": '<path d="M12 2l8 3v6c0 5-3.5 9.5-8 11-4.5-1.5-8-6-8-11V5z"/><path d="M8.5 12.5l2.5 2.5 4.5-5"/>',
    "help": '<circle cx="12" cy="12" r="10"/><path d="M9.1 9a3 3 0 0 1 5.8 1c0 2-3 3-3 3"/><path d="M12 17h.01"/>',
    "spark": '<path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3"/>',
}


def icon(name, size=20):
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="black" '
           'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">' + ICONS[name] + "</svg>")
    url = "url(\"data:image/svg+xml;utf8," + quote(svg) + "\")"
    return html.Span(className="ico", style={"--i": url, "width": f"{size}px", "height": f"{size}px"})


def sidebar(keys=None, tour=True):
    """Barre laterale : seulement les ecrans disponibles (keys), dans l'ordre de VIEWS."""
    items = []
    views = [v for v in VIEWS if keys is None or v[0] in keys]
    for i, (k, label, _, ic) in enumerate(views):
        items.append(html.Div(id=f"nav-{k}", className="nav-item" + (" active" if k == "market" else ""), n_clicks=0,
                              children=[icon(ic), html.Span(label, className="nav-label"),
                                        html.Span(f"Alt {i + 1}", className="nav-kbd")]))
    bottom = []
    if tour:  # bouton tutoriel seulement si tour.py est la
        bottom.append(html.Div(id="tour-btn", className="nav-item small", children=[icon("help", 18), html.Span("Tutoriel", className="nav-label"),
                                                                    html.Span("?", className="nav-kbd")]))
    bottom.append(html.Div(id="fx-btn", className="nav-item small", children=[icon("spark", 18), html.Span("Fond anime", className="nav-label"),
                                                                  html.Span("", className="nav-kbd")]))
    return html.Div(id="sidebar", className="sidebar", children=[
        html.Div(className="nav-top", children=items),
        html.Div(className="nav-bottom", children=bottom),
    ])


def view_header(key, keys=None):
    views = [v for v in VIEWS if keys is None or v[0] in keys]
    for i, (k, label, desc, ic) in enumerate(views):
        if k == key:
            return [html.Div(className="vh-icon", children=icon(ic, 22)),
                    html.Div([html.Div(label, className="vh-title"), html.Div(desc, className="vh-sub")]),
                    html.Span(style={"flex": 1}),
                    html.Span(f"Alt {i + 1}", className="kbd")]
    return []


def css(c):
    """c = dict de couleurs"""
    return f"""
:root {{ --acc:{c['ACCENT']}; --bg:{c['BG']}; --panel:{c['PANEL']}; --grid:{c['GRID']}; --txt:{c['TXT']}; --muted:{c['MUTED']}; }}
* {{ box-sizing:border-box; }}
body {{ font-family:'Segoe UI Variable Text','Segoe UI','Inter',system-ui,sans-serif; -webkit-font-smoothing:antialiased; overflow:hidden; }}
.mono, .tape, .kpi .v, table.m, input, .dash-input-element {{ font-family:{c['FONT']} !important; }}
::-webkit-scrollbar {{ width:8px; height:8px; }}
::-webkit-scrollbar-thumb {{ background:#232b37; border-radius:8px; }}
::-webkit-scrollbar-thumb:hover {{ background:#3a4454; }}
::-webkit-scrollbar-track {{ background:transparent; }}

/* --- structure --- */
.shell {{ display:flex; flex-direction:column; height:100vh; }}
.topbar {{ height:54px; flex:none; display:flex; align-items:center; gap:12px; padding:0 16px 0 14px;
          background:linear-gradient(180deg, rgba(14,18,24,0.96), rgba(7,9,12,0.92)); border-bottom:1px solid var(--grid) !important;
          backdrop-filter:blur(10px); user-select:none; }}
.logo {{ font-family:{c['FONT']}; color:var(--acc); font-weight:700; letter-spacing:3px; font-size:14px; margin-right:6px; }}
.body {{ flex:1; display:flex; min-height:0; position:relative; }}
.main {{ flex:1; min-width:0; overflow-y:auto; overflow-x:hidden; margin-left:64px; scroll-behavior:smooth; }}

/* --- barre laterale --- */
.sidebar {{ position:absolute; z-index:50; top:0; bottom:0; left:0; width:64px; padding:12px 10px;
           background:rgba(9,12,17,0.97); border-right:1px solid var(--grid); display:flex; flex-direction:column;
           justify-content:space-between; transition:width .22s cubic-bezier(.2,.8,.2,1), box-shadow .22s; overflow:hidden; user-select:none; }}
.sidebar:hover {{ width:232px; box-shadow:12px 0 40px rgba(0,0,0,.55); }}
.nav-top, .nav-bottom {{ display:flex; flex-direction:column; gap:4px; }}
.nav-item {{ position:relative; display:flex; align-items:center; gap:14px; height:44px; padding:0 12px; border-radius:10px;
            color:var(--muted); cursor:pointer; white-space:nowrap; transition:background .15s, color .15s; }}
.nav-item.small {{ height:38px; }}
.nav-item:hover {{ background:rgba(169,112,255,0.08); color:var(--txt); }}
.nav-item.active {{ background:rgba(169,112,255,0.14); color:var(--acc); }}
.nav-item.active::before {{ content:''; position:absolute; left:-10px; top:10px; bottom:10px; width:3px; border-radius:3px;
            background:var(--acc); box-shadow:0 0 12px var(--acc); animation:grow .25s ease; }}
@keyframes grow {{ from {{ transform:scaleY(0); }} to {{ transform:scaleY(1); }} }}
.nav-label {{ font-size:13.5px; font-weight:500; opacity:0; transform:translateX(-6px); transition:opacity .18s, transform .18s; }}
.nav-kbd {{ margin-left:auto; font-size:10.5px; color:#4d5665; opacity:0; transition:opacity .18s; font-family:{c['FONT']}; }}
.sidebar:hover .nav-label {{ opacity:1; transform:none; }}
.sidebar:hover .nav-kbd {{ opacity:1; }}
.ico {{ flex:none; display:inline-block; background:currentColor; -webkit-mask:var(--i) center/contain no-repeat; mask:var(--i) center/contain no-repeat; }}

/* --- en-tete d'ecran --- */
.view-header {{ display:flex; align-items:center; gap:14px; padding:18px 22px 6px 22px; }}
.vh-icon {{ width:42px; height:42px; border-radius:12px; display:flex; align-items:center; justify-content:center; color:var(--acc);
           background:rgba(169,112,255,0.12); border:1px solid rgba(169,112,255,0.25); }}
.vh-title {{ font-size:19px; font-weight:600; color:#eef1f5; letter-spacing:.2px; }}
.vh-sub {{ font-size:12.5px; color:var(--muted); margin-top:2px; }}
.kbd {{ font-family:{c['FONT']}; font-size:11px; color:var(--muted); border:1px solid var(--grid); border-bottom-width:2px;
        border-radius:6px; padding:2px 7px; background:#0b0f15; }}

/* --- onglets dash caches : la navigation passe par la barre laterale --- */
.tab-hidden {{ display:none !important; }}
.view {{ padding:6px 22px 26px 22px; animation:viewin .32s cubic-bezier(.2,.8,.2,1); }}
@keyframes viewin {{ from {{ opacity:0; transform:translateY(8px); }} to {{ opacity:1; transform:none; }} }}

/* --- cartes et controles plus doux --- */
.panel:empty {{ display:none; }}
.panel {{ border-radius:12px !important; border:1px solid var(--grid) !important; background:linear-gradient(180deg, #10151c, #0d1117) !important;
          padding:12px 14px !important; }}
.js-plotly-plot, .dash-graph {{ border-radius:12px; overflow:hidden; }}
.ctrl {{ background:rgba(14,18,24,0.6); border:1px solid var(--grid); border-radius:12px; padding:10px 14px !important; margin-bottom:8px; }}
button {{ border-radius:8px !important; transition:transform .08s, background .15s, box-shadow .15s; }}
button:hover {{ box-shadow:0 0 0 3px rgba(169,112,255,0.18); }}
button:active {{ transform:scale(.97); }}
.dash-input-container, .dash-input-element, input {{ border-radius:8px !important; transition:border-color .15s, box-shadow .15s; }}
.dash-input-element:focus, input:focus {{ outline:none; border-color:var(--acc) !important; box-shadow:0 0 0 3px rgba(169,112,255,0.2); }}
.tape {{ border-radius:0; background:rgba(5,7,10,0.85) !important; }}
.badge {{ border-radius:6px; font-family:{c['FONT']}; }}

/* --- recherche / palette --- */
.search-pill {{ display:flex; align-items:center; gap:10px; height:34px; padding:0 12px; border-radius:9px; cursor:pointer;
               border:1px solid var(--grid); background:#0b0f15; color:var(--muted); font-size:12.5px; min-width:230px;
               transition:border-color .15s, color .15s; }}
.search-pill:hover {{ border-color:var(--acc); color:var(--txt); }}
#qt-pal-back {{ position:fixed; inset:0; z-index:10000; background:rgba(3,4,8,.6); backdrop-filter:blur(3px);
               display:flex; justify-content:center; align-items:flex-start; padding-top:14vh; animation:fadein .15s; }}
@keyframes fadein {{ from {{ opacity:0; }} }}
#qt-pal {{ width:600px; max-width:92vw; background:#0e1218; border:1px solid #2a3240; border-radius:14px; overflow:hidden;
          box-shadow:0 30px 80px rgba(0,0,0,.7), 0 0 0 1px rgba(169,112,255,.15); animation:palin .18s cubic-bezier(.2,.8,.2,1); }}
@keyframes palin {{ from {{ opacity:0; transform:translateY(-10px) scale(.98); }} }}
#qt-pal input {{ width:100%; border:none !important; border-bottom:1px solid var(--grid) !important; border-radius:0 !important;
                background:transparent; color:var(--txt); font-size:16px; padding:16px 18px; box-shadow:none !important;
                font-family:'Segoe UI',system-ui,sans-serif !important; }}
#qt-pal .list {{ max-height:380px; overflow-y:auto; padding:6px; }}
#qt-pal .sec {{ font-size:10.5px; color:#4d5665; text-transform:uppercase; letter-spacing:1px; padding:10px 12px 4px; }}
#qt-pal .it {{ display:flex; align-items:center; gap:12px; padding:9px 12px; border-radius:9px; cursor:pointer; color:var(--txt); font-size:13.5px; }}
#qt-pal .it .d {{ color:var(--muted); font-size:12px; }}
#qt-pal .it .k {{ margin-left:auto; }}
#qt-pal .it.sel {{ background:rgba(169,112,255,0.16); color:#fff; }}
#qt-pal .foot {{ display:flex; gap:16px; padding:8px 14px; border-top:1px solid var(--grid); color:#4d5665; font-size:11px; }}
"""

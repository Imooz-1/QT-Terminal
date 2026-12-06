"""
theme.py
Le style commun a tous les ecrans : couleurs, mise en forme des graphes Plotly, CSS de base,
fond anime, logo, et petits composants reutilises partout (kpi, tableau, inputs...).
"""
import os
import sys
import base64

import numpy as np

import plotly.graph_objects as go
from dash import dcc, html

# ---------------------------------------------------------------- style
BG, GRID = "#07090c", "#1c232d"
PANEL_SOLID = "#0e1218"
PANEL = "rgba(14,18,24,0.80)"  # semi transparent pour laisser voir le fond anime
ACCENT, CYAN, RED, GREEN, TXT, MUTED = "#a970ff", "#2ec4ff", "#ff4d5e", "#29d391", "#d7dde5", "#6b7685"
FONT = "JetBrains Mono, Consolas, Menlo, monospace"
PALETTE = [RED, ACCENT, "#ffe066", GREEN, CYAN, "#5b8cff", "#ff9f43", "#ff7ad9", "#9be564", "#c0c7d1"]
SCALE = [[0, "#0b1d3a"], [0.25, "#1f4e9c"], [0.5, "#2ec4ff"], [0.75, "#a970ff"], [1, "#ff4d5e"]]


def base_layout(fig, height=None, title=None):
    fig.update_layout(
        template="plotly_dark", paper_bgcolor=PANEL, plot_bgcolor=PANEL,
        font=dict(family=FONT, color=TXT, size=11), margin=dict(l=50, r=20, t=40 if title else 20, b=40),
        title=dict(text=title, font=dict(color=ACCENT, size=13), x=0.01) if title else None,
        legend=dict(bgcolor="rgba(0,0,0,0)", orientation="h", y=1.04, x=0),
        hovermode="x unified",
    )
    fig.update_xaxes(gridcolor=GRID, zerolinecolor=GRID)
    fig.update_yaxes(gridcolor=GRID, zerolinecolor=GRID)
    if height:
        fig.update_layout(height=height)
    return fig


def scene(xt, yt, zt):
    ax = lambda t: dict(title=t, backgroundcolor=PANEL, gridcolor=GRID, color=MUTED, showbackground=True)
    return dict(xaxis=ax(xt), yaxis=ax(yt), zaxis=ax(zt), bgcolor=PANEL,
                camera=dict(eye=dict(x=1.6, y=-1.6, z=0.9)), aspectmode="manual",
                aspectratio=dict(x=1.2, y=1.2, z=0.7))


CSS = f"""
body {{ background:{BG}; color:{TXT}; font-family:{FONT}; margin:0; }}
#bg-fx {{ position:fixed; inset:0; z-index:0; pointer-events:none; }}
#react-entry-point {{ position:relative; z-index:1; }}
.topbar {{ display:flex; align-items:center; gap:14px; padding:8px 16px; background:rgba(0,0,0,0.85);
          border-bottom:1px solid {ACCENT}; }}
.logo {{ color:{ACCENT}; font-weight:700; letter-spacing:2px; }}
.badge {{ padding:2px 8px; border:1px solid; font-size:11px; }}
input, .inp {{ background:{PANEL}; color:{ACCENT}; border:1px solid {GRID}; font-family:{FONT};
         padding:4px 8px; }}
button {{ background:{ACCENT}; color:#000; border:none; font-family:{FONT}; font-weight:700;
         padding:5px 14px; cursor:pointer; }}
button:hover {{ background:#c9a6ff; }}
#fx-btn {{ background:transparent; color:{MUTED}; border:1px solid {GRID}; font-weight:400; }}
#fx-btn:hover {{ color:{ACCENT}; border-color:{ACCENT}; }}
.panel {{ background:{PANEL}; border:1px solid {GRID}; padding:10px; }}
.lbl {{ color:{MUTED}; font-size:11px; text-transform:uppercase; margin-right:6px; }}
.ctrl {{ display:flex; flex-wrap:wrap; gap:18px; align-items:center; padding:8px 4px; }}
.radio label {{ margin-right:10px; cursor:pointer; }}
.radio input {{ accent-color:{ACCENT}; }}
.kpi {{ display:inline-block; margin-right:28px; }}
.kpi .v {{ font-size:18px; color:{TXT}; }}
table.m {{ border-collapse:collapse; font-size:12px; width:100%; }}
table.m td, table.m th {{ border-bottom:1px solid {GRID}; padding:4px 8px; text-align:right; }}
table.m th {{ color:{ACCENT}; font-weight:400; }}
table.m td:first-child {{ text-align:left; color:{MUTED}; }}
.tab {{ background:rgba(7,9,12,0.75) !important; color:{MUTED} !important; border:none !important;
        border-bottom:2px solid {GRID} !important; font-family:{FONT}; padding:8px !important; }}
.tab--selected {{ color:{ACCENT} !important; border-bottom:2px solid {ACCENT} !important; }}
.note {{ color:{MUTED}; font-size:11px; }}
.tape {{ display:flex; gap:26px; padding:6px 16px; background:#05070a; border-bottom:1px solid {GRID};
         overflow:hidden; white-space:nowrap; font-size:12px; }}
.tape .q {{ display:inline-flex; gap:8px; align-items:baseline; }}
.tape .n {{ color:{MUTED}; }}
.tape .p {{ color:{TXT}; }}
.dot {{ display:inline-block; width:8px; height:8px; border-radius:50%; margin-right:6px; }}
.dot.live {{ background:{GREEN}; box-shadow:0 0 8px {GREEN}; animation:blink 1.2s infinite; }}
.dot.off {{ background:{RED}; }}
@keyframes blink {{ 50% {{ opacity:0.25; }} }}
.flashup {{ animation:fu 1.2s; }} .flashdn {{ animation:fd 1.2s; }}
@keyframes fu {{ from {{ background:rgba(41,211,145,0.35); }} to {{ background:transparent; }} }}
@keyframes fd {{ from {{ background:rgba(255,77,94,0.35); }} to {{ background:transparent; }} }}
/* overrides des composants Dash 4 (sinon texte sombre sur fond sombre) */
.dash-options-list-option-text, .dash-options-list-option {{ color:{TXT} !important; font-size:12px; }}
.dash-options-list-option.selected .dash-options-list-option-text {{ color:{ACCENT} !important; }}
.dash-input-container, .dash-input-element {{ background:{PANEL} !important; color:{ACCENT} !important;
        border-color:{GRID} !important; font-family:{FONT} !important; }}
.dash-slider-mark {{ color:{MUTED} !important; font-size:10px; }}
.dash-slider-range, .dash-slider-thumb {{ background:{ACCENT} !important; border-color:{ACCENT} !important; }}
.dash-slider-track {{ background:{GRID} !important; }}
"""


FX_JS = r"""
<script>
// Fond anime : trajectoires de prix (marches aleatoires) qui se dessinent en continu + grille qui defile.
// Bouton FX en haut a droite pour couper (le choix est retenu dans le navigateur).
(function () {
  const c = document.createElement('canvas');
  c.id = 'bg-fx';
  document.body.prepend(c);
  const ctx = c.getContext('2d');
  let W = 0, H = 0;
  function resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    W = window.innerWidth; H = window.innerHeight;
    c.width = W * dpr; c.height = H * dpr;
    c.style.width = W + 'px'; c.style.height = H + 'px';
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }
  resize();
  window.addEventListener('resize', resize);

  let on = true;
  try { on = localStorage.getItem('qt-fx') !== 'off'; } catch (e) {}

  const COLS = ['169,112,255', '46,196,255', '41,211,145', '255,77,94'];
  function randn() {
    let u = 0, v = 0;
    while (u === 0) u = Math.random();
    while (v === 0) v = Math.random();
    return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v);
  }
  function newPath(delay) {
    return {
      x: -delay, y: H * (0.2 + 0.6 * Math.random()),
      sig: 1.2 + Math.random() * 2.5, drift: (Math.random() - 0.5) * 0.25,
      col: COLS[Math.floor(Math.random() * COLS.length)],
      speed: 1.2 + Math.random() * 1.8, pts: [], life: 1
    };
  }
  let paths = Array.from({ length: 9 }, (_, i) => newPath(i * 140));
  let gridOff = 0;

  function frame() {
    requestAnimationFrame(frame);
    if (document.hidden) return;
    ctx.clearRect(0, 0, W, H);
    if (!on) return;

    // grille qui defile lentement
    gridOff = (gridOff + 0.25) % 60;
    ctx.strokeStyle = 'rgba(28,35,45,0.55)';
    ctx.lineWidth = 1;
    ctx.beginPath();
    for (let x = -gridOff; x < W; x += 60) { ctx.moveTo(x, 0); ctx.lineTo(x, H); }
    for (let y = 0; y < H; y += 60) { ctx.moveTo(0, y); ctx.lineTo(W, y); }
    ctx.stroke();

    // trajectoires
    for (let k = 0; k < paths.length; k++) {
      const p = paths[k];
      if (p.x < W) {
        p.x += p.speed;
        if (p.x >= 0) {
          p.y += p.drift + p.sig * randn() * 0.9;
          p.y = Math.max(20, Math.min(H - 20, p.y));
          p.pts.push([p.x, p.y]);
        }
      } else {
        p.life -= 0.006;
        if (p.life <= 0) { paths[k] = newPath(Math.random() * 300); continue; }
      }
      if (p.pts.length < 2) continue;
      ctx.strokeStyle = 'rgba(' + p.col + ',' + (0.22 * p.life) + ')';
      ctx.lineWidth = 1.3;
      ctx.beginPath();
      ctx.moveTo(p.pts[0][0], p.pts[0][1]);
      for (let i = 1; i < p.pts.length; i++) ctx.lineTo(p.pts[i][0], p.pts[i][1]);
      ctx.stroke();
      // tete lumineuse
      if (p.x < W) {
        const [hx, hy] = p.pts[p.pts.length - 1];
        const g = ctx.createRadialGradient(hx, hy, 0, hx, hy, 10);
        g.addColorStop(0, 'rgba(' + p.col + ',0.9)');
        g.addColorStop(1, 'rgba(' + p.col + ',0)');
        ctx.fillStyle = g;
        ctx.beginPath(); ctx.arc(hx, hy, 10, 0, 2 * Math.PI); ctx.fill();
      }
    }
  }
  requestAnimationFrame(frame);

  document.addEventListener('click', function (e) {
    if (e.target.closest && e.target.closest('#fx-btn')) {
      on = !on;
      try { localStorage.setItem('qt-fx', on ? 'on' : 'off'); } catch (err) {}
    }
  });
})();
</script>
"""
# ---------------------------------------------------------------- logo
# logo.png dans le dossier (ex : ma photo GitHub) -> utilise partout (barre du haut, onglet, exe).
# sinon l'icone QT par defaut. Dans l'exe, les fichiers sont dans sys._MEIPASS.
BASE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))


def logo_uri():
    for f in ("logo.png", "logo.jpg", "logo.jpeg", "qt_icon.png"):
        p = os.path.join(BASE_DIR, f)
        if os.path.exists(p):
            ext = "jpeg" if f.endswith(("jpg", "jpeg")) else "png"
            with open(p, "rb") as fh:
                return f"data:image/{ext};base64," + base64.b64encode(fh.read()).decode()
    return ""


LOGO = logo_uri()


def empty_fig(msg=""):
    f = base_layout(go.Figure(), title=msg)
    f.update_xaxes(visible=False); f.update_yaxes(visible=False)
    return f


def radio(id_, options, value):
    return dcc.RadioItems(id=id_, options=options, value=value, inline=True, className="radio")



def num(id_, val, w="64px", step="any"):
    return dcc.Input(id=id_, type="number", value=val, step=step, style={"width": w})



def badge(source):
    col = {"LIVE": GREEN, "CACHE": ACCENT, "SYNTH": RED}[source]
    txt = {"LIVE": "DATA LIVE (yfinance)", "CACHE": "DATA CACHE LOCAL", "SYNTH": "DONNEES SYNTHETIQUES (hors ligne)"}[source]
    return html.Span(txt, className="badge", style={"color": col, "borderColor": col})



def kpi(lbl, val, col=TXT, cls=""):
    return html.Span([html.Div(lbl, className="lbl"), html.Div(val, className="v " + cls, style={"color": col})],
                     className="kpi")



def _table(head, rows):
    return html.Table([html.Tr([html.Th(h) for h in head])] +
                      [html.Tr([html.Td(c, style=st) for c, st in r]) for r in rows], className="m")



def fmt_metric(k, v):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "-"
    if k in ("CAGR", "Vol", "Max DD", "Hit rate", "Exposure"):
        return f"{v:.1%}"
    if k == "Turnover/an":
        return f"{v:.1f}x"
    return f"{v:.2f}"



def usd(x, sign=False):
    return (f"{x:+,.0f} $" if sign else f"{x:,.0f} $").replace(",", " ")




MOIS = ["janvier", "fevrier", "mars", "avril", "mai", "juin", "juillet", "aout", "septembre", "octobre", "novembre", "decembre"]


def fdate(d):
    return f"{d.day} {MOIS[d.month - 1]} {d.year}"


def money(x):
    return f"{x:,.0f} $".replace(",", " ")



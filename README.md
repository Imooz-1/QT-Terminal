# QT Terminal

Mon terminal de recherche quant, en Python (Dash + Plotly), branche sur les donnees Yahoo Finance.

![QT Terminal](screenshot.png)

Je le construis petit a petit : chaque ecran est un module independant (`view_*.py`) charge automatiquement par `app.py`.

## Ecrans

| Ecran | Contenu |
|---|---|
| Market | cotations live (bandeau 10 s), intraday 1 min avec VWAP, daily 3 ans, KPIs |
| Greeks 3D | surfaces 3D de gamma, delta, vega, theta, vanna, charm, vomma (spot x maturite ou spot x vol) |
| Vol surface / GEX | surface de vol implicite reelle (IV recalculee par Brent), smiles, gamma exposure des dealers, gamma flip |

## Lancer

```
pip install -r requirements.txt
python app.py
```

Puis ouvrir http://127.0.0.1:8050. Le badge en haut indique d'ou viennent les donnees (LIVE, CACHE ou donnees synthetiques si pas d'internet).


## Structure

- `app.py`
- `data.py`
- `greeks.py`
- `theme.py`
- `ui.py`
- `view_greeks.py`
- `view_market.py`
- `view_vol.py`

## Prochaines etapes

- moteur de backtest
- labo de structuration (Heston, autocall)
- algo systematique + paper trading
- simulateur de desk (hedging de l'autocall)
- vol desk (prime de volatilite)
- deflated Sharpe, walk-forward, suivi hors echantillon
- version application (.exe), palette de commandes, tutoriel

## Limites

Yahoo Finance est une source gratuite et non officielle (options parfois retardees d'environ 15 min). Aucun broker reel n'est branche : tout le trading est en paper.

import plotly.graph_objects as go
from nicegui import ui

import datenbank as db

# Farben
BLAU   = '#3b82f6'
GRUEN  = '#22c55e'
ROT    = '#ef4444'
GELB   = '#f59e0b'
GRAU   = '#94a3b8'
LILA   = '#8b5cf6'


def _fig_balken(kategorien: list, werte: list, farben: list, titel: str) -> go.Figure:
    max_wert = max(werte) if any(v > 0 for v in werte) else 1
    fig = go.Figure(
        go.Bar(
            x=kategorien,
            y=werte,
            marker_color=farben,
            text=werte,
            textposition='outside',
            textfont={'size': 13},
            cliponaxis=False,
        )
    )
    fig.update_layout(
        title={'text': titel, 'font': {'size': 14}, 'x': 0},
        margin={'t': 50, 'b': 60, 'l': 30, 'r': 20},
        height=290,
        plot_bgcolor='#f8fafc',
        paper_bgcolor='white',
        yaxis={
            'gridcolor': '#e2e8f0',
            'showgrid': True,
            'range': [0, max_wert * 1.35],
            'tickformat': 'd',
        },
        xaxis={'tickangle': -20},
        font={'family': 'Inter, sans-serif', 'size': 12},
        showlegend=False,
    )
    return fig


def _fig_kreis(labels: list, werte: list, farben: list, titel: str) -> go.Figure:
    fig = go.Figure(
        go.Pie(
            labels=labels,
            values=werte,
            marker_colors=farben,
            hole=0.45,
            textinfo='value',
            textposition='inside',
            insidetextfont={'size': 13, 'color': 'white'},
            hovertemplate='%{label}: %{value}<extra></extra>',
        )
    )
    fig.update_layout(
        title={'text': titel, 'font': {'size': 14}, 'x': 0, 'y': 0.97},
        margin={'t': 50, 'b': 30, 'l': 10, 'r': 10},
        height=280,
        paper_bgcolor='white',
        font={'family': 'Inter, sans-serif', 'size': 12},
        showlegend=True,
        legend={
            'orientation': 'h',
            'y': -0.08,
            'x': 0.5,
            'xanchor': 'center',
        },
    )
    return fig


def erstelle_dashboard_seite():
    ui.label('Dashboard').classes('seiten-titel')
    ui.label('Kennzahlen auf einen Blick.').classes('seiten-untertitel')

    # ── Daten laden ──────────────────────────────────────────────────────────
    we_liste  = db.lade_wareneingang()
    wa_liste  = db.lade_warenausgang()
    lp_liste  = db.lade_lagerplaetze()
    tr_liste  = db.lade_transporte()

    # Wareneingang: offen (Strategiert) vs. verfügbar/gesperrt
    we_strategiert = sum(1 for z in we_liste if z.get('zustand') == '1 – Strategiert')
    we_verfuegbar  = sum(1 for z in we_liste if z.get('zustand') == '0 – verfügbar')
    we_gesperrt    = sum(1 for z in we_liste if z.get('zustand') == '2 – Gesperrt')

    # Warenausgang: offen (Strategiert) vs. verfügbar/gesperrt
    wa_strategiert = sum(1 for z in wa_liste if z.get('zustand') == '1 – Strategiert')
    wa_verfuegbar  = sum(1 for z in wa_liste if z.get('zustand') == '0 – verfügbar')
    wa_gesperrt    = sum(1 for z in wa_liste if z.get('zustand') == '2 – Gesperrt')

    # Lagerplätze: frei vs. belegt
    lp_frei   = sum(1 for p in lp_liste if p.get('belegt', 'Nein') == 'Nein')
    lp_belegt = sum(1 for p in lp_liste if p.get('belegt', 'Nein') == 'Ja')

    # Nachschübe: offen (Strategiert) vs. abgeschlossen
    ns_offen        = sum(1 for t in tr_liste if t.get('transporttyp') == 'Nachschub' and t.get('zustand') == '1 – Strategiert')
    ns_abgeschlossen = sum(1 for t in tr_liste if t.get('transporttyp') == 'Nachschub' and t.get('zustand') == '3 – Abgeschlossen')

    # ── KPI-Boxen ────────────────────────────────────────────────────────────
    with ui.row().classes('statistik-raster w-full mb-4'):
        for label, wert, farbe in [
            ('Wareneingänge gesamt', len(we_liste),  '#3b82f6'),
            ('Warenausgänge gesamt', len(wa_liste),  '#8b5cf6'),
            ('Lagerplätze gesamt',   len(lp_liste),  '#0891b2'),
            ('Nachschübe offen',     ns_offen,        '#f59e0b'),
        ]:
            with ui.column().classes('statistik-box'):
                ui.label(label).classes('statistik-beschriftung')
                ui.label(str(wert)).classes('statistik-wert').style(f'color: {farbe}')

    # ── Diagramm-Raster ──────────────────────────────────────────────────────
    with ui.row().classes('w-full gap-4 flex-wrap'):

        # 1) Wareneingang – Balkendiagramm
        with ui.column().classes('karte flex-1').style('min-width: 320px'):
            fig_we = _fig_balken(
                kategorien=['0 – Verfügbar', '1 – Strategiert', '2 – Gesperrt'],
                werte=[we_verfuegbar, we_strategiert, we_gesperrt],
                farben=[GRUEN, GELB, ROT],
                titel='Offene Aufträge – Wareneingang',
            )
            ui.plotly(fig_we).classes('w-full')

        # 2) Warenausgang – Balkendiagramm
        with ui.column().classes('karte flex-1').style('min-width: 320px'):
            fig_wa = _fig_balken(
                kategorien=['0 – Verfügbar', '1 – Strategiert', '2 – Gesperrt'],
                werte=[wa_verfuegbar, wa_strategiert, wa_gesperrt],
                farben=[GRUEN, GELB, ROT],
                titel='Offene Aufträge – Warenausgang',
            )
            ui.plotly(fig_wa).classes('w-full')

    with ui.row().classes('w-full gap-4 flex-wrap'):

        # 3) Lagerplätze – Kreisdiagramm
        with ui.column().classes('karte flex-1').style('min-width: 320px'):
            fig_lp = _fig_kreis(
                labels=['Frei', 'Belegt'],
                werte=[lp_frei, lp_belegt],
                farben=[GRUEN, ROT],
                titel='Freie vs. belegte Lagerplätze',
            )
            ui.plotly(fig_lp).classes('w-full')

        # 4) Nachschübe – Kreisdiagramm
        with ui.column().classes('karte flex-1').style('min-width: 320px'):
            if ns_offen == 0 and ns_abgeschlossen == 0:
                with ui.column().classes('items-center justify-center').style('height:260px'):
                    ui.icon('refresh').style('font-size:40px; color:#cbd5e1')
                    ui.label('Nachschübe – Kreisdiagramm').classes('text-sm font-semibold text-slate-500 mt-2')
                    ui.label('Keine Nachschub-Transporte vorhanden.').classes('text-xs text-slate-400')
            else:
                fig_ns = _fig_kreis(
                    labels=['Offen', 'Abgeschlossen'],
                    werte=[ns_offen, ns_abgeschlossen],
                    farben=[GELB, GRUEN],
                    titel='Nachschübe – Offen vs. Abgeschlossen',
                )
                ui.plotly(fig_ns).classes('w-full')

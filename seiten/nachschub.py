import datenbank as db
from nicegui import ui


# ---------------------------------------------------------------------------
# Gerät-Rahmen (Smartphone-Look)
# ---------------------------------------------------------------------------
def _geraet_rahmen(inhalt_funktion):
    with ui.column().classes('items-center justify-start w-full').style('padding: 24px 0'):
        with ui.column().style(
            'width: 360px;'
            'background: #1a1f2e;'
            'border-radius: 40px;'
            'padding: 14px 10px;'
            'box-shadow: 0 20px 60px rgba(0,0,0,0.45), 0 0 0 2px #2d3448;'
            'gap: 0;'
        ):
            # Notch
            with ui.row().classes('justify-center w-full').style('margin-bottom: 6px'):
                ui.html(
                    '<div style="width:100px; height:20px; background:#111827;'
                    ' border-radius:20px; display:flex; align-items:center;'
                    ' justify-content:center; gap:6px;">'
                    '<div style="width:8px;height:8px;border-radius:50%;background:#374151"></div>'
                    '<div style="width:30px;height:6px;border-radius:4px;background:#374151"></div>'
                    '</div>'
                )
            # Display
            display = ui.column().style(
                'width: 340px;'
                'min-height: 580px;'
                'background: #f8fafc;'
                'border-radius: 28px;'
                'overflow: hidden;'
                'gap: 0;'
            )
            inhalt_funktion(display)

            # Home-Button
            with ui.row().classes('justify-center w-full').style('margin-top: 8px'):
                ui.html(
                    '<div style="width:48px;height:48px;border-radius:50%;'
                    'background:#2d3448;border:2px solid #374151;"></div>'
                )


# ---------------------------------------------------------------------------
# Detailansicht: Nachschub-Transport abschliessen
# ---------------------------------------------------------------------------
def _zeige_detail(display: ui.column, transport: dict):
    quellplatz_key = transport.get('quellplatz', '')
    zielplatz_key  = transport.get('zielplatz', '')
    artikel_nr     = transport.get('artikel_nr', '')

    # Bestand auf dem Quellplatz (R-Platz) holen
    bestand    = db.finde_bestandseintrag(quellplatz_key, artikel_nr) if quellplatz_key else None
    # Lagerplatz-Objekte holen
    quell_lp   = db.finde_lagerplatz_nach_platz(quellplatz_key) if quellplatz_key else None
    ziel_lp    = db.finde_lagerplatz_nach_platz(zielplatz_key)  if zielplatz_key  else None

    display.clear()
    with display:
        # Kopfzeile mit Zurück-Button
        with ui.row().style(
            'background: linear-gradient(135deg, #d97706, #f59e0b);'
            'padding: 14px 14px 12px; gap: 8px; width: 100%; align-items: center'
        ):
            with ui.row().style(
                'width:30px; height:30px; border-radius:50%; background:rgba(255,255,255,0.2);'
                'align-items:center; justify-content:center; cursor:pointer; flex-shrink:0'
            ).on('click', lambda: _zeige_liste(display)):
                ui.html('<span class="material-icons" style="color:white;font-size:18px">arrow_back</span>')
            with ui.column().style('gap: 1px'):
                ui.label('Nachschub').style('color: white; font-size: 16px; font-weight: 700')
                ui.label(f'Transport-Nr.: {transport.get("transport_nr", "–")}').style(
                    'color: rgba(255,255,255,0.8); font-size: 11px'
                )

        # Infos zum Transport
        with ui.column().style('padding: 16px 16px 0; gap: 0; width: 100%'):
            def info_zeile(label: str, wert: str):
                with ui.row().style(
                    'width:100%; justify-content:space-between; align-items:center;'
                    'padding: 10px 0; border-bottom: 1px solid #e2e8f0;'
                ):
                    ui.label(label).style('color: #64748b; font-size: 13px')
                    ui.label(wert).style('color: #1e293b; font-weight: 600; font-size: 13px')

            info_zeile('Artikel Nr.',        transport.get('artikel_nr', '–'))
            info_zeile('Artikelbezeichnung', transport.get('artikelbezeichnung', '–'))
            info_zeile('Ist-Menge',          str(transport.get('ist_menge', '–')))

        # Platz-Visualisierung: R-Platz → K-Platz
        with ui.column().style('padding: 14px 16px; width: 100%; gap: 10px'):
            # Quellplatz (R)
            with ui.column().style(
                'background: #fff7ed; border: 1px solid #fed7aa;'
                'border-radius: 12px; padding: 12px 14px; gap: 3px; width: 100%'
            ):
                ui.label('QUELLPLATZ (R-PLATZ)').style(
                    'color: #c2410c; font-size: 10px; font-weight: 700; letter-spacing: 0.5px'
                )
                ui.label(quellplatz_key or '–').style(
                    'color: #9a3412; font-size: 24px; font-weight: 800'
                )
                if quell_lp:
                    ui.label(quell_lp.get('platzbezeichnung', '')).style(
                        'color: #ea580c; font-size: 12px'
                    )

            # Pfeil
            with ui.row().classes('justify-center w-full'):
                ui.html(
                    '<span class="material-icons" style="color:#d97706;font-size:28px">arrow_downward</span>'
                )

            # Zielplatz (K)
            if ziel_lp:
                with ui.column().style(
                    'background: #f0fdf4; border: 1px solid #bbf7d0;'
                    'border-radius: 12px; padding: 12px 14px; gap: 3px; width: 100%'
                ):
                    ui.label('ZIELPLATZ (K-PLATZ)').style(
                        'color: #15803d; font-size: 10px; font-weight: 700; letter-spacing: 0.5px'
                    )
                    ui.label(zielplatz_key).style(
                        'color: #14532d; font-size: 24px; font-weight: 800'
                    )
                    ui.label(ziel_lp.get('platzbezeichnung', '')).style(
                        'color: #16a34a; font-size: 12px'
                    )
            else:
                with ui.column().style(
                    'background: #fef2f2; border: 1px solid #fecaca;'
                    'border-radius: 12px; padding: 12px 14px; gap: 4px; width: 100%'
                ):
                    ui.html('<span class="material-icons" style="color:#ef4444;font-size:24px">warning</span>')
                    ui.label('Zielplatz nicht gefunden.').style(
                        'color: #dc2626; font-size: 13px; font-weight: 600'
                    )

        # Aktionsbuttons
        with ui.row().style(
            'padding: 8px 16px 16px; gap: 8px; width: 100%; justify-content: space-between'
        ):
            def bestaetigen():
                if not bestand or not ziel_lp:
                    ui.notify('Transport kann nicht abgeschlossen werden.', type='warning')
                    return

                # Bestand vom R-Platz auf K-Platz verschieben
                alter_platz_key = bestand.get('platz', '')
                bestand['platz']         = zielplatz_key
                bestand['transport_knz'] = 'N'
                db.aktualisiere_bestand(bestand)

                # Alten R-Platz (Quellplatz) wieder freigeben
                if quell_lp:
                    quell_lp['belegt']       = 'Nein'
                    quell_lp['transport_knz'] = 'N'
                    db.aktualisiere_lagerplatz(quell_lp)

                # Zielplatz (K-Platz) als belegt markieren und KNZ zurücksetzen
                ziel_lp['belegt']       = 'Ja'
                ziel_lp['transport_knz'] = 'N'
                db.aktualisiere_lagerplatz(ziel_lp)

                # Transport als abgeschlossen markieren
                transport['zustand'] = '3 – Abgeschlossen'
                db.aktualisiere_transport(transport)

                ui.notify(
                    f'Nachschub abgeschlossen: {alter_platz_key} → {zielplatz_key}',
                    type='positive',
                )
                _zeige_liste(display)

            ui.button('Zurück', icon='arrow_back', on_click=lambda: _zeige_liste(display)).props(
                'flat color=grey'
            ).style('flex: 1')
            if bestand and ziel_lp:
                ui.button('Abschliessen', icon='check', on_click=bestaetigen).props(
                    'color=amber-8'
                ).style('flex: 1')


# ---------------------------------------------------------------------------
# Listenansicht: Offene Nachschub-Transporte
# ---------------------------------------------------------------------------
def _zeige_liste(display: ui.column):
    display.clear()
    with display:
        # Kopfzeile
        with ui.column().style(
            'background: linear-gradient(135deg, #d97706, #f59e0b);'
            'padding: 16px 16px 12px; gap: 2px; width: 100%'
        ):
            ui.label('Nachschub').style('color: white; font-size: 17px; font-weight: 700')
            ui.label('Strategierte Nachschub-Transporte').style(
                'color: rgba(255,255,255,0.75); font-size: 11px'
            )

        # Nur strategierte Nachschub-Transporte anzeigen
        offene = [
            t for t in db.lade_transporte()
            if t.get('transporttyp') == 'Nachschub'
            and t.get('zustand', '') == '1 – Strategiert'
        ]

        liste = ui.column().style(
            'width: 100%; overflow-y: auto; max-height: 500px; gap: 0; flex: 1'
        )
        with liste:
            if not offene:
                with ui.column().style(
                    'width: 100%; height: 500px; align-items: center;'
                    'justify-content: center; gap: 12px'
                ):
                    ui.html(
                        '<span class="material-icons" style="font-size:56px;color:#cbd5e1">'
                        'check_circle</span>'
                    )
                    ui.label('Keine offenen Nachschub-Transporte').style(
                        'color: #94a3b8; font-weight: 600; font-size: 14px; text-align: center'
                    )
                    ui.label('Alle Nachschübe erledigt.').style(
                        'color: #cbd5e1; font-size: 12px; text-align: center'
                    )
            else:
                for transport in offene:
                    def karte_klick(t=transport, d=display):
                        _zeige_detail(d, t)

                    with ui.card().style(
                        'width: calc(100% - 16px); margin: 6px 8px;'
                        'border-radius: 12px; padding: 12px 14px;'
                        'box-shadow: 0 2px 8px rgba(0,0,0,0.08); cursor: pointer;'
                        'border-left: 4px solid #d97706; background: white; box-sizing: border-box;'
                    ).on('click', karte_klick):
                        with ui.row().style(
                            'width:100%; justify-content:space-between; align-items:flex-start'
                        ):
                            with ui.column().style('gap: 2px'):
                                ui.label(transport.get('transport_nr', '–')).style(
                                    'font-weight: 700; color: #1e293b; font-size: 14px'
                                )
                                ui.label(
                                    transport.get('artikelbezeichnung',
                                                  transport.get('artikel_nr', '–'))
                                ).style('color: #64748b; font-size: 12px')
                            with ui.column().classes('items-end').style('gap: 2px'):
                                ui.label(
                                    f'{transport.get("quellplatz", "–")} → '
                                    f'{transport.get("zielplatz", "–")}'
                                ).style('color: #d97706; font-weight: 600; font-size: 12px')
                                ui.label(
                                    f'Menge: {transport.get("ist_menge", "0")}'
                                ).style('color: #94a3b8; font-size: 11px')


# ---------------------------------------------------------------------------
# Hauptinhalt der Nachschub-Seite
# ---------------------------------------------------------------------------
def erstelle_nachschub_seite():
    ui.add_head_html(
        '<link href="https://fonts.googleapis.com/icon?family=Material+Icons" rel="stylesheet">'
    )

    ui.label('Nachschub').classes('seiten-titel')
    ui.label(
        'Offene Nachschub-Transporte abarbeiten – R-Platz zu K-Platz.'
    ).classes('seiten-untertitel')

    _geraet_rahmen(lambda d: _zeige_liste(d))

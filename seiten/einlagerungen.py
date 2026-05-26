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
# Detailansicht: Einlagerung innerhalb des Geräts
# ---------------------------------------------------------------------------
def _zeige_detail(display: ui.column, we_zeile: dict):
    # Reservierten Platz aus der WE-Zeile lesen (wurde beim Strategieren gesetzt)
    platz_key = we_zeile.get('reservierter_platz', '')
    platz = db.finde_lagerplatz_nach_platz(platz_key) if platz_key else None

    display.clear()
    with display:
        # Kopfzeile mit Zurück-Button
        with ui.row().style(
            'background: linear-gradient(135deg, #2563eb, #3b82f6);'
            'padding: 14px 14px 12px; gap: 8px; width: 100%; align-items: center'
        ):
            with ui.row().style(
                'width:30px; height:30px; border-radius:50%; background:rgba(255,255,255,0.2);'
                'align-items:center; justify-content:center; cursor:pointer; flex-shrink:0'
            ).on('click', lambda: _zeige_liste(display)):
                ui.html('<span class="material-icons" style="color:white;font-size:18px">arrow_back</span>')
            with ui.column().style('gap: 1px'):
                ui.label('Einlagern').style('color: white; font-size: 16px; font-weight: 700')
                ui.label(f'WE-Nr.: {we_zeile.get("we_nr", "–")}').style(
                    'color: rgba(255,255,255,0.8); font-size: 11px'
                )

        # Infos zum Auftrag
        with ui.column().style('padding: 16px 16px 0; gap: 0; width: 100%'):
            def info_zeile(label: str, wert: str):
                with ui.row().style(
                    'width:100%; justify-content:space-between; align-items:center;'
                    'padding: 10px 0; border-bottom: 1px solid #e2e8f0;'
                ):
                    ui.label(label).style('color: #64748b; font-size: 13px')
                    ui.label(wert).style('color: #1e293b; font-weight: 600; font-size: 13px')

            info_zeile('Artikel Nr.', we_zeile.get('artikel_nr', '–'))
            info_zeile('Artikelbezeichnung', we_zeile.get('artikelbezeichnung', '–'))
            info_zeile('Ist-Menge', str(we_zeile.get('ist_menge', '–')))
            info_zeile('Ladehilfsmittel', we_zeile.get('ladehilfsmittel', '–'))

        # Lagerplatz-Box
        with ui.column().style('padding: 14px 16px; width: 100%'):
            if platz:
                with ui.column().style(
                    'background: #eff6ff; border: 1px solid #bfdbfe;'
                    'border-radius: 12px; padding: 14px 16px; gap: 3px; width: 100%'
                ):
                    ui.label('GEFUNDENER LAGERPLATZ').style(
                        'color: #2563eb; font-size: 10px; font-weight: 700; letter-spacing: 0.5px'
                    )
                    ui.label(platz.get('platz', '–')).style(
                        'color: #1e40af; font-size: 26px; font-weight: 800'
                    )
                    ui.label(platz.get('platzbezeichnung', '')).style(
                        'color: #3b82f6; font-size: 12px'
                    )
            else:
                with ui.column().style(
                    'background: #fef2f2; border: 1px solid #fecaca;'
                    'border-radius: 12px; padding: 14px 16px; gap: 4px; width: 100%'
                ):
                    ui.html('<span class="material-icons" style="color:#ef4444;font-size:28px">warning</span>')
                    ui.label('Kein freier Lagerplatz verfügbar.').style(
                        'color: #dc2626; font-size: 13px; font-weight: 600'
                    )

        # Buttons unten im Gerät
        with ui.row().style(
            'padding: 8px 16px 16px; gap: 8px; width: 100%; justify-content: space-between'
        ):
            def bestaetigen():
                if not platz:
                    return
                platz['transport_knz'] = 'N'
                platz['belegt'] = 'Ja'
                db.aktualisiere_lagerplatz(platz)
                we_zeile['zustand'] = '0 – verfügbar'
                we_zeile['reservierter_platz'] = ''
                db.aktualisiere_wareneingang(we_zeile)

                # Artikel-Stammdaten für ISO-Einheit und Bezeichnung holen
                artikel = db.finde_artikel_nach_nummer(we_zeile.get('artikel_nr', ''))
                bezeichnung = artikel.get('bezeichnung', we_zeile.get('artikelbezeichnung', '')) if artikel else we_zeile.get('artikelbezeichnung', '')
                iso_einheit = artikel.get('iso_einheit', 'STK') if artikel else 'STK'

                # Bestandseintrag schreiben
                neuer_eintrag = {
                    'platz':             platz['platz'],
                    'artikel_nr':        we_zeile.get('artikel_nr', ''),
                    'bezeichnung':       bezeichnung,
                    'nve':               '',
                    'menge':             we_zeile.get('ist_menge', '0'),
                    'iso_einheit':       iso_einheit,
                    'zustand':           '0 – verfügbar',
                    'transport_knz':     'N',
                    'kommissionier_knz': 'N',
                    'auslager_knz':      'N',
                }
                neuer_eintrag['id'] = db.anlege_bestand(neuer_eintrag)

                ui.notify(f'Eingelagert auf Platz {platz["platz"]} – Bestand aktualisiert.', type='positive')
                _zeige_liste(display)

            ui.button('Zurück', icon='arrow_back', on_click=lambda: _zeige_liste(display)).props(
                'flat color=grey'
            ).style('flex: 1')
            if platz:
                ui.button('Einlagern', icon='check', on_click=bestaetigen).props(
                    'color=primary'
                ).style('flex: 1')


# ---------------------------------------------------------------------------
# Listenansicht: Strategierte Aufträge
# ---------------------------------------------------------------------------
def _zeige_liste(display: ui.column):
    display.clear()
    with display:
        # Kopfzeile
        with ui.column().style(
            'background: linear-gradient(135deg, #2563eb, #3b82f6);'
            'padding: 16px 16px 12px; gap: 2px; width: 100%'
        ):
            ui.label('Einlagerungen').style('color: white; font-size: 17px; font-weight: 700')
            ui.label('Strategierte Aufträge').style(
                'color: rgba(255,255,255,0.75); font-size: 11px'
            )

        # Auftragsliste
        strategierte = [
            z for z in db.lade_wareneingang()
            if z.get('zustand', '') == '1 – Strategiert'
        ]

        liste = ui.column().style('width: 100%; overflow-y: auto; max-height: 500px; gap: 0; flex: 1')
        with liste:
            if not strategierte:
                with ui.column().style(
                    'width: 100%; height: 500px; align-items: center; justify-content: center; gap: 12px'
                ):
                    ui.html('<span class="material-icons" style="font-size:56px;color:#cbd5e1">check_circle</span>')
                    ui.label('Keine offenen Einlageraufträge').style(
                        'color: #94a3b8; font-weight: 600; font-size: 14px; text-align: center'
                    )
                    ui.label('Alle Aufträge erledigt.').style(
                        'color: #cbd5e1; font-size: 12px; text-align: center'
                    )
            else:
                for we in strategierte:
                    def karte_klick(wz=we, d=display):
                        _zeige_detail(d, wz)

                    with ui.card().style(
                        'width: calc(100% - 16px); margin: 6px 8px;'
                        'border-radius: 12px; padding: 12px 14px;'
                        'box-shadow: 0 2px 8px rgba(0,0,0,0.08); cursor: pointer;'
                        'border-left: 4px solid #2563eb; background: white; box-sizing: border-box;'
                    ).on('click', karte_klick):
                        with ui.row().style('width:100%; justify-content:space-between; align-items:flex-start'):
                            with ui.column().style('gap: 2px'):
                                ui.label(we.get('we_nr', '–')).style(
                                    'font-weight: 700; color: #1e293b; font-size: 14px'
                                )
                                ui.label(we.get('artikelbezeichnung', we.get('artikel_nr', '–'))).style(
                                    'color: #64748b; font-size: 12px'
                                )
                            with ui.column().classes('items-end').style('gap: 2px'):
                                ui.label(f'Menge: {we.get("ist_menge", "0")}').style(
                                    'color: #2563eb; font-weight: 600; font-size: 12px'
                                )
                                ui.label(we.get('ladehilfsmittel', '')).style(
                                    'color: #94a3b8; font-size: 11px'
                                )


# ---------------------------------------------------------------------------
# Hauptinhalt der Einlagerungen-Seite
# ---------------------------------------------------------------------------
def erstelle_einlagerungen_seite():
    ui.add_head_html(
        '<link href="https://fonts.googleapis.com/icon?family=Material+Icons" rel="stylesheet">'
    )

    ui.label('Einlagerungen').classes('seiten-titel')
    ui.label('Strategierte Wareneingänge auf freie Lagerplätze einlagern.').classes('seiten-untertitel')

    def init(display: ui.column):
        _zeige_liste(display)

    _geraet_rahmen(init)

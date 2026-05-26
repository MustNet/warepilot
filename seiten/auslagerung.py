import datenbank as db
from nicegui import ui


def _menge_als_float(wert) -> float:
    try:
        return float(str(wert or '0').replace(',', '.'))
    except ValueError:
        return 0.0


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
            with ui.row().classes('justify-center w-full').style('margin-bottom: 6px'):
                ui.html(
                    '<div style="width:100px; height:20px; background:#111827;'
                    ' border-radius:20px; display:flex; align-items:center;'
                    ' justify-content:center; gap:6px;">'
                    '<div style="width:8px;height:8px;border-radius:50%;background:#374151"></div>'
                    '<div style="width:30px;height:6px;border-radius:4px;background:#374151"></div>'
                    '</div>'
                )
            display = ui.column().style(
                'width: 340px;'
                'min-height: 580px;'
                'background: #f8fafc;'
                'border-radius: 28px;'
                'overflow: hidden;'
                'gap: 0;'
            )
            inhalt_funktion(display)
            with ui.row().classes('justify-center w-full').style('margin-top: 8px'):
                ui.html(
                    '<div style="width:48px;height:48px;border-radius:50%;'
                    'background:#2d3448;border:2px solid #374151;"></div>'
                )


def _schliesse_auslagerung_ab(bestand: dict, wa_zeile: dict, typ: str, wa_platz: dict):
    soll = _menge_als_float(wa_zeile.get('soll_menge', '0'))

    if typ == 'teil':
        bestand_menge = _menge_als_float(bestand.get('menge', '0'))
        bestand['menge'] = str(round(max(0.0, bestand_menge - soll), 4))
        bestand['kommissionier_knz'] = 'N'
        bestand['auslager_knz'] = 'N'
        db.aktualisiere_bestand(bestand)

        neuer_eintrag = {
            'platz': wa_platz.get('platz', ''),
            'artikel_nr': bestand.get('artikel_nr', ''),
            'bezeichnung': bestand.get('bezeichnung', ''),
            'nve': bestand.get('nve', ''),
            'menge': str(round(soll, 4)),
            'iso_einheit': bestand.get('iso_einheit', ''),
            'zustand': '0 – verfügbar',
            'transport_knz': 'N',
            'kommissionier_knz': 'N',
            'auslager_knz': 'N',
        }
        neuer_eintrag['id'] = db.anlege_bestand(neuer_eintrag)
        

    elif typ == 'voll':
        orig = db.finde_lagerplatz_nach_platz(bestand.get('platz', ''))
        if orig:
            orig['belegt'] = 'Nein'
            db.aktualisiere_lagerplatz(orig)

        bestand['platz'] = wa_platz.get('platz', '')
        bestand['kommissionier_knz'] = 'N'
        bestand['auslager_knz'] = 'N'
        db.aktualisiere_bestand(bestand)

    wa_platz['belegt'] = 'Ja'
    db.aktualisiere_lagerplatz(wa_platz)

    wa_zeile['ist_menge'] = str(soll)
    wa_zeile['zustand'] = '0 – verfügbar'
    wa_zeile['reservierter_bestand_platz'] = ''
    wa_zeile['auslager_typ'] = ''
    db.aktualisiere_warenausgang(wa_zeile)


def _zeige_detail(display: ui.column, wa_zeile: dict):
    platz_key = wa_zeile.get('reservierter_bestand_platz', '')
    artikel_nr = wa_zeile.get('artikel_nr', '')
    bestand = db.finde_bestandseintrag(platz_key, artikel_nr) if platz_key else None
    typ = wa_zeile.get('auslager_typ', '')

    display.clear()
    with display:
        with ui.row().style(
            'background: linear-gradient(135deg, #0891b2, #06b6d4);'
            'padding: 14px 14px 12px; gap: 8px; width: 100%; align-items: center'
        ):
            with ui.row().style(
                'width:30px; height:30px; border-radius:50%; background:rgba(255,255,255,0.2);'
                'align-items:center; justify-content:center; cursor:pointer; flex-shrink:0'
            ).on('click', lambda: _zeige_liste(display)):
                ui.html('<span class="material-icons" style="color:white;font-size:18px">arrow_back</span>')
            with ui.column().style('gap: 1px'):
                ui.label('Auslagern').style('color: white; font-size: 16px; font-weight: 700')
                ui.label(f'WA-Nr.: {wa_zeile.get("wa_nr", "-")}').style(
                    'color: rgba(255,255,255,0.8); font-size: 11px'
                )

        with ui.column().style('padding: 16px 16px 0; gap: 0; width: 100%'):
            def info_zeile(label: str, wert: str):
                with ui.row().style(
                    'width:100%; justify-content:space-between; align-items:center;'
                    'padding: 10px 0; border-bottom: 1px solid #e2e8f0;'
                ):
                    ui.label(label).style('color: #64748b; font-size: 13px')
                    ui.label(wert).style('color: #1e293b; font-weight: 600; font-size: 13px')

            info_zeile('Artikel Nr.', wa_zeile.get('artikel_nr', '-'))
            info_zeile('Artikelbezeichnung', wa_zeile.get('artikelbezeichnung', '-'))
            info_zeile('Soll-Menge', str(wa_zeile.get('soll_menge', '-')))
            info_zeile('Art', 'Vollauslagerung' if typ == 'voll' else 'Teilentnahme')

        with ui.column().style('padding: 14px 16px; width: 100%'):
            if bestand:
                if typ == 'teil':
                    farbe_bg = '#ecfdf5'
                    farbe_border = '#6ee7b7'
                    farbe_label = '#059669'
                    farbe_platz = '#065f46'
                    knz_text = 'Kommissionier-KNZ gesetzt'
                    knz_farbe = '#10b981'
                else:
                    farbe_bg = '#eff6ff'
                    farbe_border = '#bfdbfe'
                    farbe_label = '#2563eb'
                    farbe_platz = '#1e40af'
                    knz_text = 'Auslager-KNZ gesetzt'
                    knz_farbe = '#3b82f6'

                with ui.column().style(
                    f'background: {farbe_bg}; border: 1px solid {farbe_border};'
                    'border-radius: 12px; padding: 14px 16px; gap: 4px; width: 100%'
                ):
                    ui.label('ENTNAHMEORT').style(
                        f'color: {farbe_label}; font-size: 10px; font-weight: 700; letter-spacing: 0.5px'
                    )
                    ui.label(bestand.get('platz', '-')).style(
                        f'color: {farbe_platz}; font-size: 26px; font-weight: 800'
                    )
                    ui.label(
                        f'Bestand: {bestand.get("menge", "0")} {bestand.get("iso_einheit", "")}'
                    ).style('color: #64748b; font-size: 12px')
                    ui.label(knz_text).style(
                        f'color: {knz_farbe}; font-size: 11px; font-weight: 600; margin-top: 4px'
                    )
            else:
                with ui.column().style(
                    'background: #fef2f2; border: 1px solid #fecaca;'
                    'border-radius: 12px; padding: 14px 16px; gap: 4px; width: 100%'
                ):
                    ui.html('<span class="material-icons" style="color:#ef4444;font-size:28px">warning</span>')
                    ui.label('Kein Bestand verfuegbar.').style(
                        'color: #dc2626; font-size: 13px; font-weight: 600'
                    )

        with ui.row().style(
            'padding: 8px 16px 16px; gap: 8px; width: 100%; justify-content: space-between'
        ):
            def bestaetigen():
                if not bestand:
                    return
                wa_platz = db.finde_wa_platz()
                if not wa_platz:
                    ui.notify('Kein Warenausgangsplatz (Platztyp WA) vorhanden.', type='warning')
                    return

                _schliesse_auslagerung_ab(bestand, wa_zeile, typ, wa_platz)
                art = 'Teilentnahme' if typ == 'teil' else 'Vollauslagerung'
                ui.notify(f'{art} abgeschlossen.', type='positive')
                _zeige_liste(display)

            ui.button('Zurueck', icon='arrow_back', on_click=lambda: _zeige_liste(display)).props(
                'flat color=grey'
            ).style('flex: 1')
            if bestand:
                ui.button('Auslagern', icon='check', on_click=bestaetigen).props(
                    'color=cyan-8'
                ).style('flex: 1')


def _zeige_liste(display: ui.column):
    display.clear()
    with display:
        with ui.column().style(
            'background: linear-gradient(135deg, #0891b2, #06b6d4);'
            'padding: 16px 16px 12px; gap: 2px; width: 100%'
        ):
            ui.label('Auslagerung').style('color: white; font-size: 17px; font-weight: 700')
            ui.label('Strategierte Auftraege').style(
                'color: rgba(255,255,255,0.75); font-size: 11px'
            )

        strategierte = [
            z for z in db.lade_warenausgang()
            if z.get('zustand', '') == '1 – Strategiert'
        ]

        liste = ui.column().style('width: 100%; overflow-y: auto; max-height: 500px; gap: 0; flex: 1')
        with liste:
            if not strategierte:
                with ui.column().style(
                    'width: 100%; height: 500px; align-items: center; justify-content: center; gap: 12px'
                ):
                    ui.html('<span class="material-icons" style="font-size:56px;color:#cbd5e1">check_circle</span>')
                    ui.label('Keine offenen Auslagerauftraege').style(
                        'color: #94a3b8; font-weight: 600; font-size: 14px; text-align: center'
                    )
                    ui.label('Alle Auftraege erledigt.').style(
                        'color: #cbd5e1; font-size: 12px; text-align: center'
                    )
            else:
                for wa in strategierte:
                    hat_bestand = bool(wa.get('reservierter_bestand_platz'))
                    rand_farbe = '#0891b2' if hat_bestand else '#ef4444'
                    typ_text = (
                        'Vollauslagerung' if wa.get('auslager_typ') == 'voll'
                        else 'Teilentnahme' if wa.get('auslager_typ') == 'teil'
                        else '-'
                    )

                    def karte_klick(wz=wa, d=display):
                        _zeige_detail(d, wz)

                    with ui.card().style(
                        f'width: calc(100% - 16px); margin: 6px 8px;'
                        f'border-radius: 12px; padding: 12px 14px;'
                        f'box-shadow: 0 2px 8px rgba(0,0,0,0.08); cursor: pointer;'
                        f'border-left: 4px solid {rand_farbe}; background: white; box-sizing: border-box;'
                    ).on('click', karte_klick):
                        with ui.row().style(
                            'width:100%; justify-content:space-between; align-items:flex-start'
                        ):
                            with ui.column().style('gap: 2px'):
                                ui.label(wa.get('wa_nr', '-')).style(
                                    'font-weight: 700; color: #1e293b; font-size: 14px'
                                )
                                ui.label(
                                    wa.get('artikelbezeichnung', wa.get('artikel_nr', '-'))
                                ).style('color: #64748b; font-size: 12px')
                            with ui.column().classes('items-end').style('gap: 2px'):
                                ui.label(f'Menge: {wa.get("soll_menge", "0")}').style(
                                    'color: #0891b2; font-weight: 600; font-size: 12px'
                                )
                                ui.label(typ_text).style('color: #94a3b8; font-size: 11px')


def erstelle_auslagerung_seite():
    ui.add_head_html(
        '<link href="https://fonts.googleapis.com/icon?family=Material+Icons" rel="stylesheet">'
    )
    ui.label('Auslagerung').classes('seiten-titel')
    ui.label('Strategierte Warenausgaenge aus dem Lager auslagern.').classes('seiten-untertitel')

    _geraet_rahmen(lambda d: _zeige_liste(d))

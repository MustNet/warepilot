import csv
import io

import datenbank as db
import openpyxl
from nicegui import ui

from csv_export import speichere_csv_vorlage

# ---------------------------------------------------------------------------
# Spaltendefinition der Wareneingangtabelle
# ---------------------------------------------------------------------------
WARENEINGANG_SPALTEN = [
    {'name': 'lieferanten_nr',    'label': 'Lieferantennummer',   'field': 'lieferanten_nr',    'align': 'left', 'sortable': True},
    {'name': 'we_nr',             'label': 'Wareneingangsnummer', 'field': 'we_nr',             'align': 'left', 'sortable': True},
    {'name': 'lieferschein_nr',   'label': 'Lieferscheinnummer',  'field': 'lieferschein_nr',   'align': 'left'},
    {'name': 'artikel_nr',        'label': 'Artikel Nr.',         'field': 'artikel_nr',        'align': 'left', 'sortable': True},
    {'name': 'artikelbezeichnung','label': 'Artikelbezeichnung',  'field': 'artikelbezeichnung','align': 'left'},
    {'name': 'soll_menge',        'label': 'Soll-Menge',          'field': 'soll_menge',        'align': 'right', 'sortable': True},
    {'name': 'ist_menge',         'label': 'Ist-Menge',           'field': 'ist_menge',         'align': 'right', 'sortable': True},
    {'name': 'ladehilfsmittel',   'label': 'Ladehilfsmittel',     'field': 'ladehilfsmittel',   'align': 'left'},
    {'name': 'zustand',           'label': 'Zustand',             'field': 'zustand',           'align': 'left'},
]

LADEHILFSMITTEL_OPTIONEN = ['Palette', 'Karton', 'Gitterbox', 'Behälter', 'Lose']
ZUSTAND_OPTIONEN = ['0 – verfügbar', '1 – Strategiert', '2 – Gesperrt']

CSV_VORLAGE_KOPFZEILE = 'lieferanten_nr;we_nr;lieferschein_nr;artikel_nr;artikelbezeichnung;soll_menge;ist_menge;ladehilfsmittel;zustand'
PFLICHTFELDER = {'we_nr', 'artikel_nr'}


def _lieferanten_optionen() -> dict[str, str]:
    """Gibt ein Dict {lieferanten_nr: 'nr – name'} für ui.select zurück."""
    return {
        lf['lieferanten_nr']: f'{lf["lieferanten_nr"]} – {lf.get("name", "")}'
        for lf in db.lade_lieferanten()
    }


# ---------------------------------------------------------------------------
# Hilfsfunktionen: Lagerplatz-Reservierung beim Strategieren
# ---------------------------------------------------------------------------
def _reserviere_lagerplatz(we_zeile: dict):
    """Findet einen freien Platz und setzt Transport-KNZ=J. Speichert Platz-Key in we_zeile."""
    platz = db.finde_freien_lagerplatz()
    if platz:
        platz['transport_knz'] = 'J'
        we_zeile['reservierter_platz'] = platz['platz']
        db.aktualisiere_lagerplatz(platz)
    else:
        we_zeile['reservierter_platz'] = ''


def _gib_reservierung_frei(we_zeile: dict):
    """Setzt Transport-KNZ des reservierten Platzes zurück auf N."""
    platz_key = we_zeile.get('reservierter_platz', '')
    if platz_key:
        platz = db.finde_lagerplatz_nach_platz(platz_key)
        if platz:
            platz['transport_knz'] = 'N'
            db.aktualisiere_lagerplatz(platz)
    we_zeile['reservierter_platz'] = ''


# ---------------------------------------------------------------------------
# Hilfsfunktion: Artikelwerte übernehmen
# ---------------------------------------------------------------------------
def _uebernehme_artikelwerte(artikel_nr: str, bezeichnungsfeld) -> bool:
    artikel = db.finde_artikel_nach_nummer(artikel_nr)
    if not artikel:
        bezeichnungsfeld.set_value('')
        return False
    bezeichnungsfeld.set_value(str(artikel.get('bezeichnung', '') or ''))
    return True


# ---------------------------------------------------------------------------
# Hilfsfunktion: Zahlenfeld
# ---------------------------------------------------------------------------
def _zahlenfeld(bezeichnung: str, wert: str = '') -> ui.input:
    feld = ui.input(bezeichnung, value=wert).classes('w-full')
    feld.props('type=number min=0')
    return feld


# ---------------------------------------------------------------------------
# Dialog: Wareneingang anlegen
# ---------------------------------------------------------------------------
def dialog_wareneingang_anlegen(zeilen: list, tabelle, zaehler_label):
    with ui.dialog() as dialog, ui.card().style('width: 640px; max-width: 95vw'):
        ui.label('Neuen Wareneingang anlegen').classes('text-lg font-bold mb-4')

        artikel_optionen    = db.hole_artikel_optionen()
        lf_optionen         = _lieferanten_optionen()
        auto_we_nr          = db.naechste_we_nr()

        with ui.row().classes('w-full gap-2'):
            eingabe_lieferanten_nr = ui.select(
                lf_optionen,
                label='Lieferantennummer',
                with_input=True,
            ).classes('flex-1')
            with ui.column().classes('flex-1 gap-0'):
                ui.label('Wareneingangsnummer').classes('text-xs text-slate-400')
                ui.label(auto_we_nr).classes('text-sm font-semibold text-slate-700').style(
                    'padding: 6px 0; border-bottom: 1px solid #e2e8f0'
                )

        eingabe_lieferschein_nr = ui.input('Lieferscheinnummer').classes('w-full')

        eingabe_artikel_nr = ui.select(
            artikel_optionen,
            label='Artikel Nr.',
            on_change=lambda e: _uebernehme_artikelwerte(e.value, eingabe_artikelbezeichnung),
        ).classes('w-full').props('use-input input-debounce=0')

        eingabe_artikelbezeichnung = ui.input('Artikelbezeichnung').classes('w-full').props('readonly')

        if not artikel_optionen:
            ui.label(
                'Noch keine Artikel vorhanden. Bitte zuerst Artikel in den Stammdaten anlegen.'
            ).classes('text-sm text-amber-600')

        with ui.row().classes('w-full gap-2'):
            eingabe_soll_menge = _zahlenfeld('Soll-Menge')
            eingabe_ist_menge  = _zahlenfeld('Ist-Menge')

        eingabe_ladehilfsmittel = ui.select(
            LADEHILFSMITTEL_OPTIONEN, label='Ladehilfsmittel', value='Palette'
        ).classes('w-full')

        eingabe_zustand = ui.select(
            ZUSTAND_OPTIONEN, label='Zustand', value='0 – verfügbar'
        ).classes('w-full')

        def speichern():
            artikel_nr = str(eingabe_artikel_nr.value or '').strip()
            if not artikel_nr:
                ui.notify('Bitte eine Artikel Nr. auswählen.', type='warning')
                return
            if not _uebernehme_artikelwerte(artikel_nr, eingabe_artikelbezeichnung):
                ui.notify('Die Artikel Nr. wurde nicht in den Artikelstammdaten gefunden.', type='warning')
                return
            neue_zeile = {
                'lieferanten_nr':     str(eingabe_lieferanten_nr.value or '').strip(),
                'we_nr':              auto_we_nr,
                'lieferschein_nr':    str(eingabe_lieferschein_nr.value or '').strip(),
                'artikel_nr':         artikel_nr,
                'artikelbezeichnung': eingabe_artikelbezeichnung.value,
                'soll_menge':         str(eingabe_soll_menge.value or '0').strip(),
                'ist_menge':          str(eingabe_ist_menge.value or '0').strip(),
                'ladehilfsmittel':    eingabe_ladehilfsmittel.value or '',
                'zustand':            eingabe_zustand.value or '0 – verfügbar',
                'reservierter_platz': '',
            }
            if neue_zeile['zustand'] == '1 – Strategiert':
                _reserviere_lagerplatz(neue_zeile)
                if not neue_zeile['reservierter_platz']:
                    ui.notify('Kein freier Lagerplatz verfügbar – Zustand trotzdem gespeichert.', type='warning')
            zeilen.append(neue_zeile)
            db.anlege_wareneingang(neue_zeile)
            tabelle.rows = zeilen
            tabelle.update()
            zaehler_label.set_text(str(len(zeilen)))
            dialog.close()
            ui.notify(f'Wareneingang „{auto_we_nr}" angelegt.', type='positive')

        with ui.row().classes('justify-end gap-2 mt-6 w-full'):
            ui.button('Abbrechen', on_click=dialog.close).props('flat')
            ui.button('Speichern', icon='save', on_click=speichern).props('color=primary')

    dialog.open()


# ---------------------------------------------------------------------------
# Dialog: Wareneingang bearbeiten
# ---------------------------------------------------------------------------
def dialog_wareneingang_bearbeiten(auswahl: dict, zeilen: list, tabelle):
    if not auswahl['zeile']:
        ui.notify('Bitte zuerst einen Wareneingang auswählen.', type='warning')
        return
    # auswahl['zeile'] ist eine Kopie aus dem Quasar-Event – Original per we_nr suchen
    snapshot = auswahl['zeile']
    original = next((z for z in zeilen if z.get('we_nr') == snapshot.get('we_nr')), None)
    if not original:
        ui.notify('Wareneingang nicht gefunden.', type='negative')
        return
    zeile = original

    with ui.dialog() as dialog, ui.card().style('width: 640px; max-width: 95vw'):
        ui.label('Wareneingang bearbeiten').classes('text-lg font-bold mb-4')

        artikel_optionen = db.hole_artikel_optionen()
        aktueller_artikel = str(zeile.get('artikel_nr', '')).strip()
        if aktueller_artikel and aktueller_artikel not in artikel_optionen:
            artikel_optionen.append(aktueller_artikel)

        lf_optionen = _lieferanten_optionen()

        with ui.row().classes('w-full gap-2'):
            eingabe_lieferanten_nr = ui.select(
                lf_optionen,
                label='Lieferantennummer',
                value=zeile.get('lieferanten_nr', '') or None,
                with_input=True,
            ).classes('flex-1')
            with ui.column().classes('flex-1 gap-0'):
                ui.label('Wareneingangsnummer').classes('text-xs text-slate-400')
                ui.label(zeile.get('we_nr', '–')).classes('text-sm font-semibold text-slate-700').style(
                    'padding: 6px 0; border-bottom: 1px solid #e2e8f0'
                )

        eingabe_lieferschein_nr = ui.input('Lieferscheinnummer', value=zeile.get('lieferschein_nr', '')).classes('w-full')

        eingabe_artikel_nr = ui.select(
            artikel_optionen,
            label='Artikel Nr.',
            value=zeile.get('artikel_nr', ''),
            on_change=lambda e: _uebernehme_artikelwerte(e.value, eingabe_artikelbezeichnung),
        ).classes('w-full').props('use-input input-debounce=0')

        eingabe_artikelbezeichnung = ui.input('Artikelbezeichnung', value=zeile.get('artikelbezeichnung', '')).classes(
            'w-full').props('readonly')

        _uebernehme_artikelwerte(zeile.get('artikel_nr', ''), eingabe_artikelbezeichnung)

        with ui.row().classes('w-full gap-2'):
            eingabe_soll_menge = _zahlenfeld('Soll-Menge', zeile.get('soll_menge', '0'))
            eingabe_ist_menge  = _zahlenfeld('Ist-Menge',  zeile.get('ist_menge',  '0'))

        eingabe_ladehilfsmittel = ui.select(
            LADEHILFSMITTEL_OPTIONEN, label='Ladehilfsmittel',
            value=zeile.get('ladehilfsmittel', 'Palette')
        ).classes('w-full')

        eingabe_zustand = ui.select(
            ZUSTAND_OPTIONEN, label='Zustand',
            value=zeile.get('zustand', '0 – verfügbar')
        ).classes('w-full')

        def speichern():
            artikel_nr = str(eingabe_artikel_nr.value or '').strip()
            if not artikel_nr:
                ui.notify('Bitte eine Artikel Nr. auswählen.', type='warning')
                return
            _uebernehme_artikelwerte(artikel_nr, eingabe_artikelbezeichnung)
            alter_zustand = zeile.get('zustand', '')
            neuer_zustand = eingabe_zustand.value or '0 – verfügbar'
            zeile.update({
                'lieferanten_nr':     str(eingabe_lieferanten_nr.value or '').strip(),
                'we_nr':              zeile.get('we_nr', ''),
                'lieferschein_nr':    str(eingabe_lieferschein_nr.value or '').strip(),
                'artikel_nr':         artikel_nr,
                'artikelbezeichnung': eingabe_artikelbezeichnung.value,
                'soll_menge':         str(eingabe_soll_menge.value or '0').strip(),
                'ist_menge':          str(eingabe_ist_menge.value or '0').strip(),
                'ladehilfsmittel':    eingabe_ladehilfsmittel.value or '',
                'zustand':            neuer_zustand,
            })
            if neuer_zustand == '1 – Strategiert' and alter_zustand != '1 – Strategiert':
                _reserviere_lagerplatz(zeile)
                if not zeile.get('reservierter_platz'):
                    ui.notify('Kein freier Lagerplatz verfügbar – Zustand trotzdem gespeichert.', type='warning')
            elif neuer_zustand != '1 – Strategiert' and alter_zustand == '1 – Strategiert':
                _gib_reservierung_frei(zeile)
            db.aktualisiere_wareneingang(zeile)
            tabelle.rows = zeilen
            tabelle.update()
            dialog.close()
            ui.notify('Wareneingang aktualisiert.', type='positive')

        with ui.row().classes('justify-end gap-2 mt-6 w-full'):
            ui.button('Abbrechen', on_click=dialog.close).props('flat')
            ui.button('Speichern', icon='save', on_click=speichern).props('color=primary')

    dialog.open()


# ---------------------------------------------------------------------------
# Dialog: Wareneingang löschen (mit Bestätigung)
# ---------------------------------------------------------------------------
def dialog_wareneingang_loeschen(auswahl: dict, zeilen: list, tabelle, zaehler_label):
    if not auswahl['zeile']:
        ui.notify('Bitte zuerst einen Wareneingang auswählen.', type='warning')
        return
    snapshot = auswahl['zeile']
    original = next((z for z in zeilen if z.get('we_nr') == snapshot.get('we_nr')), None)
    if not original:
        ui.notify('Wareneingang nicht gefunden.', type='negative')
        return

    with ui.dialog() as dialog, ui.card().classes('w-80'):
        ui.label('Wareneingang löschen').classes('text-lg font-bold mb-2')
        ui.label(
            f'Soll der Wareneingang „{original.get("we_nr", "?")}" wirklich gelöscht werden?'
        ).classes('text-slate-600 mb-4')

        def bestaetigen():
            if original.get('zustand') == '1 – Strategiert':
                _gib_reservierung_frei(original)
            db.loesche_wareneingang(original.get('we_nr', ''))
            zeilen.remove(original)
            auswahl['zeile'] = None
            tabelle.rows = zeilen
            tabelle.update()
            zaehler_label.set_text(str(len(zeilen)))
            dialog.close()
            ui.notify('Wareneingang gelöscht.', type='positive')

        with ui.row().classes('justify-end gap-2 w-full'):
            ui.button('Abbrechen', on_click=dialog.close).props('flat')
            ui.button('Löschen', icon='delete', on_click=bestaetigen).props('color=negative')

    dialog.open()


# ---------------------------------------------------------------------------
# Import-Hilfsfunktionen
# ---------------------------------------------------------------------------
def _zeile_aus_dict(rohdaten: dict) -> dict:
    def hole(key: str, standard: str = '') -> str:
        return str(rohdaten.get(key, standard) or standard).strip()
    return {
        'lieferanten_nr':     hole('lieferanten_nr'),
        'we_nr':              hole('we_nr'),
        'lieferschein_nr':    hole('lieferschein_nr'),
        'artikel_nr':         hole('artikel_nr'),
        'artikelbezeichnung': hole('artikelbezeichnung'),
        'soll_menge':         hole('soll_menge', '0'),
        'ist_menge':          hole('ist_menge',  '0'),
        'ladehilfsmittel':    hole('ladehilfsmittel'),
        'zustand':            hole('zustand', '0 – verfügbar'),
        'reservierter_platz': '',
    }


def _lese_csv(inhalt_bytes: bytes) -> list[dict]:
    text  = inhalt_bytes.decode('utf-8-sig')
    leser = csv.DictReader(io.StringIO(text), delimiter=';')
    fehlende = PFLICHTFELDER - set(leser.fieldnames or [])
    if fehlende:
        raise ValueError(f'Fehlende Pflichtfelder: {", ".join(sorted(fehlende))}')
    return [_zeile_aus_dict(z) for z in leser]


def _lese_xlsx(inhalt_bytes: bytes) -> list[dict]:
    arbeitsmappe  = openpyxl.load_workbook(io.BytesIO(inhalt_bytes), read_only=True, data_only=True)
    tabellenblatt = arbeitsmappe.active
    zeilen_iter   = iter(tabellenblatt.rows)
    kopfzeile     = [str(z.value or '').strip() for z in next(zeilen_iter)]
    fehlende = PFLICHTFELDER - set(kopfzeile)
    if fehlende:
        raise ValueError(f'Fehlende Pflichtfelder: {", ".join(sorted(fehlende))}')
    ergebnis = []
    for tabellenzeile in zeilen_iter:
        rohdaten = {kopfzeile[i]: str(z.value or '').strip() for i, z in enumerate(tabellenzeile)}
        ergebnis.append(_zeile_aus_dict(rohdaten))
    arbeitsmappe.close()
    return ergebnis


VORSCHAU_SPALTEN = [
    {'name': 'we_nr',           'label': 'Wareneingangsnummer', 'field': 'we_nr',           'align': 'left'},
    {'name': 'lieferanten_nr',  'label': 'Lieferantennummer',   'field': 'lieferanten_nr',  'align': 'left'},
    {'name': 'artikel_nr',      'label': 'Artikel Nr.',         'field': 'artikel_nr',      'align': 'left'},
    {'name': 'soll_menge',      'label': 'Soll-Menge',          'field': 'soll_menge',      'align': 'right'},
    {'name': 'ist_menge',       'label': 'Ist-Menge',           'field': 'ist_menge',       'align': 'right'},
]


# ---------------------------------------------------------------------------
# Dialog: Wareneingänge importieren (CSV / XLSX)
# ---------------------------------------------------------------------------
def dialog_wareneingang_importieren(zeilen: list, tabelle, zaehler_label):
    vorschau_zeilen: list = []

    with ui.dialog() as dialog, ui.card().style('width: 820px; max-width: 96vw'):
        ui.label('Wareneingänge importieren').classes('text-lg font-bold mb-2')

        with ui.row().classes('items-start gap-3 mb-4').style(
            'background:#f0f9ff; border:1px solid #bae6fd; border-radius:12px; padding:14px'
        ):
            ui.icon('info').style('color:#0284c7; font-size:20px; margin-top:2px')
            with ui.column().classes('gap-1'):
                ui.label('Unterstützte Formate: CSV (Semikolon) und XLSX').classes('text-sm font-semibold text-slate-700')
                ui.label('Erste Zeile muss die Spaltennamen enthalten.').classes('text-sm text-slate-500')
                ui.label('Pflichtfelder: we_nr, artikel_nr').classes('text-sm text-slate-500')
                ui.label(f'Kopfzeile: {CSV_VORLAGE_KOPFZEILE}').classes('text-xs text-slate-400').style('word-break:break-all')
                ui.button(
                    'CSV-Vorlage herunterladen', icon='download',
                    on_click=lambda: speichere_csv_vorlage(CSV_VORLAGE_KOPFZEILE, 'vorlage_wareneingang.csv')
                ).props('flat dense color=primary').classes('mt-1 self-start')

        ergebnis_label     = ui.label('').classes('text-sm mb-1')
        vorschau_container = ui.column().classes('w-full')

        async def datei_verarbeiten(ereignis):
            vorschau_zeilen.clear()
            vorschau_container.clear()
            ergebnis_label.set_text('')

            try:
                dateiname = ereignis.file.name.lower()
                rohbytes  = await ereignis.file.read()

                if dateiname.endswith('.xlsx'):
                    gelesene_zeilen = _lese_xlsx(rohbytes)
                    format_text = 'XLSX'
                elif dateiname.endswith('.csv'):
                    gelesene_zeilen = _lese_csv(rohbytes)
                    format_text = 'CSV'
                else:
                    ergebnis_label.set_text('❌ Ungültiges Dateiformat. Bitte CSV oder XLSX wählen.')
                    return

                if not gelesene_zeilen:
                    ergebnis_label.set_text('⚠️ Die Datei enthält keine Datenzeilen.')
                    return

                vorschau_zeilen.extend(gelesene_zeilen)
                ergebnis_label.set_text(f'✅ {len(vorschau_zeilen)} Zeile(n) aus {format_text} erkannt – Vorschau:')
                ergebnis_label.style('color:#16a34a; font-weight:600')

                with vorschau_container:
                    ui.table(
                        columns=VORSCHAU_SPALTEN,
                        rows=vorschau_zeilen[:10],
                        row_key='we_nr',
                    ).classes('w-full').props('flat dense')
                    if len(vorschau_zeilen) > 10:
                        ui.label(f'… und {len(vorschau_zeilen) - 10} weitere Zeile(n)').classes('text-xs text-slate-400 mt-1')

            except Exception as fehler:
                ergebnis_label.set_text(f'❌ Fehler: {fehler}')

        ui.upload(
            label='CSV- oder XLSX-Datei auswählen',
            on_upload=datei_verarbeiten,
            auto_upload=True,
        ).props('accept=".csv,.xlsx" flat bordered').classes('w-full mb-3')

        def importieren_bestaetigen():
            if not vorschau_zeilen:
                ui.notify('Bitte zuerst eine Datei hochladen.', type='warning')
                return
            vorhandene_nummern = {z.get('we_nr') for z in zeilen}
            neu = uebersprungen = 0
            for vz in vorschau_zeilen:
                if vz['we_nr'] in vorhandene_nummern:
                    uebersprungen += 1
                else:
                    zeilen.append(vz)
                    db.anlege_wareneingang(vz)
                    vorhandene_nummern.add(vz['we_nr'])
                    neu += 1
            tabelle.rows = zeilen
            tabelle.update()
            zaehler_label.set_text(str(len(zeilen)))
            dialog.close()
            meldung = f'{neu} Wareneingang/Wareneingänge importiert.'
            if uebersprungen:
                meldung += f' {uebersprungen} übersprungen (doppelte Wareneingangsnummer).'
            ui.notify(meldung, type='positive')

        with ui.row().classes('justify-end gap-2 mt-4 w-full'):
            ui.button('Abbrechen', on_click=dialog.close).props('flat')
            ui.button('Importieren', icon='upload', on_click=importieren_bestaetigen).props('color=teal')

    dialog.open()


# ---------------------------------------------------------------------------
# Hauptinhalt der Wareneingang-Seite
# ---------------------------------------------------------------------------
def erstelle_wareneingang_seite():
    zeilen  = db.lade_wareneingang()
    auswahl = {'zeile': None}

    ui.label('Wareneingang').classes('seiten-titel')
    ui.label('Wareneingänge erfassen, bearbeiten und importieren.').classes('seiten-untertitel')

    with ui.column().classes('karte w-full'):

        # Statistik-Boxen
        with ui.row().classes('statistik-raster w-full'):
            with ui.column().classes('statistik-box'):
                ui.label('Wareneingänge gesamt').classes('statistik-beschriftung')
                zaehler_gesamt = ui.label(str(len(zeilen))).classes('statistik-wert')

            with ui.column().classes('statistik-box'):
                ui.label('Ausgewählt').classes('statistik-beschriftung')
                zaehler_auswahl = ui.label('–').classes('statistik-wert')

        # Werkzeugleiste
        with ui.row().classes('werkzeugleiste'):
            ui.button(
                'Anlegen', icon='add',
                on_click=lambda: dialog_wareneingang_anlegen(zeilen, tabelle, zaehler_gesamt)
            ).props('color=primary')

            ui.button(
                'Bearbeiten', icon='edit',
                on_click=lambda: dialog_wareneingang_bearbeiten(auswahl, zeilen, tabelle)
            ).props('outline')

            ui.button(
                'Löschen', icon='delete',
                on_click=lambda: dialog_wareneingang_loeschen(auswahl, zeilen, tabelle, zaehler_gesamt)
            ).props('color=negative outline')

            ui.button(
                'Importieren', icon='upload',
                on_click=lambda: dialog_wareneingang_importieren(zeilen, tabelle, zaehler_gesamt)
            ).props('color=teal')

        # Tabelle
        tabelle = ui.table(
            columns=WARENEINGANG_SPALTEN,
            rows=zeilen,
            row_key='we_nr',
            selection='single',
            pagination=15,
        ).classes('w-full').props('flat')

        # Leerer Zustand
        with tabelle.add_slot('no-data'):
            with ui.column().classes('items-center q-pa-xl gap-2'):
                ui.icon('input').style('font-size:48px; color:#94a3b8')
                ui.label('Noch keine Wareneingänge vorhanden').classes('text-slate-500 font-semibold')
                ui.label('Erfasse einen neuen Wareneingang über „Anlegen".').classes('text-slate-400 text-sm')

        # Auswahl-Ereignis
        def bei_auswahl(ereignis):
            ausgewaehlte = ereignis.args.get('rows', [])
            auswahl['zeile'] = ausgewaehlte[0] if ausgewaehlte else None
            zaehler_auswahl.set_text(
                auswahl['zeile'].get('we_nr', '–') if auswahl['zeile'] else '–'
            )

        tabelle.on('selection', bei_auswahl)

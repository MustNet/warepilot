import csv
import io

import datenbank as db
import openpyxl
from nicegui import ui

from csv_export import speichere_csv_vorlage

# ---------------------------------------------------------------------------
# Spaltendefinition der Warenausgangstabelle
# ---------------------------------------------------------------------------
WARENAUSGANG_SPALTEN = [
    {'name': 'wa_nr',             'label': 'Warenausgangsnummer', 'field': 'wa_nr',             'align': 'left', 'sortable': True},
    {'name': 'kunden_nr',         'label': 'Kundennummer',        'field': 'kunden_nr',         'align': 'left', 'sortable': True},
    {'name': 'referenz_nr',       'label': 'Referenznummer',      'field': 'referenz_nr',       'align': 'left'},
    {'name': 'zustand',           'label': 'Zustand',             'field': 'zustand',           'align': 'left', 'sortable': True},
    {'name': 'artikel_nr',        'label': 'Artikel Nr.',         'field': 'artikel_nr',        'align': 'left', 'sortable': True},
    {'name': 'artikelbezeichnung','label': 'Artikelbezeichnung',  'field': 'artikelbezeichnung','align': 'left'},
    {'name': 'soll_menge',        'label': 'Soll-Menge',          'field': 'soll_menge',        'align': 'right', 'sortable': True},
    {'name': 'ist_menge',         'label': 'Ist-Menge',           'field': 'ist_menge',         'align': 'right', 'sortable': True},
]

ZUSTAND_OPTIONEN = ['0 – verfügbar', '1 – Strategiert', '2 – Gesperrt']

CSV_VORLAGE_KOPFZEILE = 'wa_nr;kunden_nr;referenz_nr;zustand;artikel_nr;artikelbezeichnung;soll_menge;ist_menge'
PFLICHTFELDER = {'artikel_nr'}


def _kunden_optionen() -> dict[str, str]:
    """Gibt ein Dict {kunden_nr: 'nr – name'} für ui.select zurück."""
    return {
        k['kunden_nr']: f'{k["kunden_nr"]} – {k.get("name", "")}'
        for k in db.lade_kunden()
    }


# ---------------------------------------------------------------------------
# Hilfsfunktionen: Bestand-Reservierung beim Strategieren
# ---------------------------------------------------------------------------
def _menge_als_float(wert) -> float:
    try:
        return float(str(wert or '0').replace(',', '.'))
    except ValueError:
        return 0.0


def _reserviere_bestand(wa_zeile: dict):
    """Setzt Auslager- oder Kommissionier-KNZ im Bestand und merkt den Platz."""
    bestand = db.finde_bestand_fuer_artikel(wa_zeile.get('artikel_nr', ''))
    if not bestand:
        wa_zeile['reservierter_bestand_platz'] = ''
        wa_zeile['auslager_typ'] = ''
        return
    soll = _menge_als_float(wa_zeile.get('soll_menge', '0'))
    bestand_menge = _menge_als_float(bestand.get('menge', '0'))
    wa_zeile['reservierter_bestand_platz'] = bestand['platz']
    if soll >= bestand_menge:
        bestand['auslager_knz'] = 'J'
        wa_zeile['auslager_typ'] = 'voll'
    else:
        bestand['kommissionier_knz'] = 'J'
        wa_zeile['auslager_typ'] = 'teil'
    db.aktualisiere_bestand(bestand)


def _gib_bestand_reservierung_frei(wa_zeile: dict):
    """Setzt KNZ im reservierten Bestandseintrag zurück."""
    platz_key  = wa_zeile.get('reservierter_bestand_platz', '')
    artikel_nr = wa_zeile.get('artikel_nr', '')
    if platz_key and artikel_nr:
        bestand = db.finde_bestandseintrag(platz_key, artikel_nr)
        if bestand:
            bestand['auslager_knz']      = 'N'
            bestand['kommissionier_knz'] = 'N'
            db.aktualisiere_bestand(bestand)
    wa_zeile['reservierter_bestand_platz'] = ''
    wa_zeile['auslager_typ'] = ''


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
# Dialog: Warenausgang anlegen
# ---------------------------------------------------------------------------
def dialog_warenausgang_anlegen(zeilen: list, tabelle, zaehler_label):
    with ui.dialog() as dialog, ui.card().style('width: 640px; max-width: 95vw'):
        ui.label('Neuen Warenausgang anlegen').classes('text-lg font-bold mb-4')

        artikel_optionen = db.hole_artikel_optionen()
        kunden_optionen  = _kunden_optionen()
        auto_wa_nr       = db.naechste_wa_nr()

        with ui.row().classes('w-full gap-2'):
            eingabe_kunden_nr = ui.select(
                kunden_optionen,
                label='Kundennummer',
                with_input=True,
            ).classes('flex-1')
            with ui.column().classes('flex-1 gap-0'):
                ui.label('Warenausgangsnummer').classes('text-xs text-slate-400')
                ui.label(auto_wa_nr).classes('text-sm font-semibold text-slate-700').style(
                    'padding: 6px 0; border-bottom: 1px solid #e2e8f0'
                )

        eingabe_referenz_nr = ui.input('Referenznummer').classes('w-full')

        eingabe_artikel_nr = ui.select(
            artikel_optionen,
            label='Artikel Nr.',
            on_change=lambda e: _uebernehme_artikelwerte(e.value, eingabe_artikelbezeichnung),
        ).classes('w-full').props('use-input input-debounce=0')

        if not artikel_optionen:
            ui.label(
                'Noch keine Artikel vorhanden. Bitte zuerst Artikel in den Stammdaten anlegen.'
            ).classes('text-sm text-amber-600')

        eingabe_artikelbezeichnung = ui.input('Artikelbezeichnung').classes('w-full').props('readonly')

        eingabe_zustand = ui.select(
            ZUSTAND_OPTIONEN, label='Zustand', value='0 – verfügbar'
        ).classes('w-full')

        with ui.row().classes('w-full gap-2'):
            eingabe_soll_menge = ui.input('Soll-Menge').classes('flex-1').props('type=number min=0')
            eingabe_ist_menge  = ui.input('Ist-Menge').classes('flex-1').props('type=number min=0')

        def speichern():
            artikel_nr = str(eingabe_artikel_nr.value or '').strip()
            if not artikel_nr:
                ui.notify('Bitte eine Artikel Nr. auswählen.', type='warning')
                return
            if not _uebernehme_artikelwerte(artikel_nr, eingabe_artikelbezeichnung):
                ui.notify('Die Artikel Nr. wurde nicht in den Artikelstammdaten gefunden.', type='warning')
                return
            neue_zeile = {
                'wa_nr':                      auto_wa_nr,
                'kunden_nr':                  str(eingabe_kunden_nr.value or '').strip(),
                'referenz_nr':                str(eingabe_referenz_nr.value or '').strip(),
                'zustand':                    eingabe_zustand.value or '0 – verfügbar',
                'artikel_nr':                 artikel_nr,
                'artikelbezeichnung':         eingabe_artikelbezeichnung.value,
                'soll_menge':                 str(eingabe_soll_menge.value or '0').strip(),
                'ist_menge':                  str(eingabe_ist_menge.value or '0').strip(),
                'reservierter_bestand_platz': '',
                'auslager_typ':               '',
            }
            if neue_zeile['zustand'] == '1 – Strategiert':
                _reserviere_bestand(neue_zeile)
                if not neue_zeile['reservierter_bestand_platz']:
                    ui.notify('Artikel nicht im Bestand verfügbar – Zustand trotzdem gespeichert.', type='warning')
            zeilen.append(neue_zeile)
            db.anlege_warenausgang(neue_zeile)
            tabelle.rows = zeilen
            tabelle.update()
            zaehler_label.set_text(str(len(zeilen)))
            dialog.close()
            ui.notify(f'Warenausgang „{auto_wa_nr}" angelegt.', type='positive')

        with ui.row().classes('justify-end gap-2 mt-6 w-full'):
            ui.button('Abbrechen', on_click=dialog.close).props('flat')
            ui.button('Speichern', icon='save', on_click=speichern).props('color=primary')

    dialog.open()


# ---------------------------------------------------------------------------
# Dialog: Warenausgang bearbeiten
# ---------------------------------------------------------------------------
def dialog_warenausgang_bearbeiten(auswahl: dict, zeilen: list, tabelle):
    if not auswahl['zeile']:
        ui.notify('Bitte zuerst einen Warenausgang auswählen.', type='warning')
        return
    snapshot = auswahl['zeile']
    zeile = next((z for z in zeilen if z.get('wa_nr') == snapshot.get('wa_nr')), None)
    if not zeile:
        ui.notify('Warenausgang nicht gefunden.', type='negative')
        return

    with ui.dialog() as dialog, ui.card().style('width: 640px; max-width: 95vw'):
        ui.label('Warenausgang bearbeiten').classes('text-lg font-bold mb-4')

        artikel_optionen = db.hole_artikel_optionen()
        aktueller_artikel = str(zeile.get('artikel_nr', '')).strip()
        if aktueller_artikel and aktueller_artikel not in artikel_optionen:
            artikel_optionen.append(aktueller_artikel)

        kunden_optionen = _kunden_optionen()

        with ui.row().classes('w-full gap-2'):
            eingabe_kunden_nr = ui.select(
                kunden_optionen,
                label='Kundennummer',
                value=zeile.get('kunden_nr', '') or None,
                with_input=True,
            ).classes('flex-1')
            with ui.column().classes('flex-1 gap-0'):
                ui.label('Warenausgangsnummer').classes('text-xs text-slate-400')
                ui.label(zeile.get('wa_nr', '–')).classes('text-sm font-semibold text-slate-700').style(
                    'padding: 6px 0; border-bottom: 1px solid #e2e8f0'
                )

        eingabe_referenz_nr = ui.input('Referenznummer', value=zeile.get('referenz_nr', '')).classes('w-full')

        eingabe_artikel_nr = ui.select(
            artikel_optionen,
            label='Artikel Nr.',
            value=zeile.get('artikel_nr', ''),
            on_change=lambda e: _uebernehme_artikelwerte(e.value, eingabe_artikelbezeichnung),
        ).classes('w-full').props('use-input input-debounce=0')

        eingabe_artikelbezeichnung = ui.input('Artikelbezeichnung', value=zeile.get('artikelbezeichnung', '')).classes(
            'w-full').props('readonly')

        _uebernehme_artikelwerte(zeile.get('artikel_nr', ''), eingabe_artikelbezeichnung)

        eingabe_zustand = ui.select(
            ZUSTAND_OPTIONEN, label='Zustand', value=zeile.get('zustand', '0 – verfügbar')
        ).classes('w-full')

        with ui.row().classes('w-full gap-2'):
            eingabe_soll_menge = ui.input('Soll-Menge', value=zeile.get('soll_menge', '0')).classes('flex-1').props('type=number min=0')
            eingabe_ist_menge  = ui.input('Ist-Menge',  value=zeile.get('ist_menge',  '0')).classes('flex-1').props('type=number min=0')

        def speichern():
            artikel_nr = str(eingabe_artikel_nr.value or '').strip()
            if not artikel_nr:
                ui.notify('Bitte eine Artikel Nr. auswählen.', type='warning')
                return
            _uebernehme_artikelwerte(artikel_nr, eingabe_artikelbezeichnung)
            alter_zustand  = zeile.get('zustand', '')
            alter_artikel  = zeile.get('artikel_nr', '')
            alter_soll     = zeile.get('soll_menge', '0')
            neuer_zustand  = eingabe_zustand.value or '0 – verfügbar'
            neue_soll_menge = str(eingabe_soll_menge.value or '0').strip()
            zeile.update({
                'wa_nr':              zeile.get('wa_nr', ''),
                'kunden_nr':          str(eingabe_kunden_nr.value or '').strip(),
                'referenz_nr':        str(eingabe_referenz_nr.value or '').strip(),
                'zustand':            neuer_zustand,
                'artikel_nr':         artikel_nr,
                'artikelbezeichnung': eingabe_artikelbezeichnung.value,
                'soll_menge':         neue_soll_menge,
                'ist_menge':          str(eingabe_ist_menge.value or '0').strip(),
            })
            if neuer_zustand == '1 – Strategiert' and alter_zustand != '1 – Strategiert':
                _reserviere_bestand(zeile)
                if not zeile.get('reservierter_bestand_platz'):
                    ui.notify('Artikel nicht im Bestand verfügbar – Zustand trotzdem gespeichert.', type='warning')
            elif neuer_zustand != '1 – Strategiert' and alter_zustand == '1 – Strategiert':
                _gib_bestand_reservierung_frei(zeile)
            elif neuer_zustand == '1 – Strategiert' and alter_zustand == '1 – Strategiert':
                if artikel_nr != alter_artikel or neue_soll_menge != alter_soll:
                    _gib_bestand_reservierung_frei(zeile)
                    _reserviere_bestand(zeile)
                    if not zeile.get('reservierter_bestand_platz'):
                        ui.notify('Artikel nicht im Bestand verfügbar – KNZ konnte nicht gesetzt werden.', type='warning')
            db.aktualisiere_warenausgang(zeile)
            tabelle.rows = zeilen
            tabelle.update()
            dialog.close()
            ui.notify('Warenausgang aktualisiert.', type='positive')

        with ui.row().classes('justify-end gap-2 mt-6 w-full'):
            ui.button('Abbrechen', on_click=dialog.close).props('flat')
            ui.button('Speichern', icon='save', on_click=speichern).props('color=primary')

    dialog.open()


# ---------------------------------------------------------------------------
# Dialog: Warenausgang löschen (mit Bestätigung)
# ---------------------------------------------------------------------------
def dialog_warenausgang_loeschen(auswahl: dict, zeilen: list, tabelle, zaehler_label):
    if not auswahl['zeile']:
        ui.notify('Bitte zuerst einen Warenausgang auswählen.', type='warning')
        return
    snapshot = auswahl['zeile']
    original = next((z for z in zeilen if z.get('wa_nr') == snapshot.get('wa_nr')), None)
    if not original:
        ui.notify('Warenausgang nicht gefunden.', type='negative')
        return

    with ui.dialog() as dialog, ui.card().classes('w-80'):
        ui.label('Warenausgang löschen').classes('text-lg font-bold mb-2')
        ui.label(
            f'Soll der Warenausgang „{original.get("wa_nr", "?")}" wirklich gelöscht werden?'
        ).classes('text-slate-600 mb-4')

        def bestaetigen():
            if original.get('zustand') == '1 – Strategiert':
                _gib_bestand_reservierung_frei(original)
            db.loesche_warenausgang(original.get('wa_nr', ''))
            zeilen.remove(original)
            auswahl['zeile'] = None
            tabelle.rows = zeilen
            tabelle.update()
            zaehler_label.set_text(str(len(zeilen)))
            dialog.close()
            ui.notify('Warenausgang gelöscht.', type='positive')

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
    artikel_nr = hole('artikel_nr')
    bezeichnung = hole('artikelbezeichnung')
    if not bezeichnung and artikel_nr:
        artikel = db.finde_artikel_nach_nummer(artikel_nr)
        if artikel:
            bezeichnung = str(artikel.get('bezeichnung', '') or '')
    return {
        'wa_nr':             hole('wa_nr'),
        'referenz_nr':       hole('referenz_nr'),
        'zustand':           hole('zustand', '0 – verfügbar'),
        'artikel_nr':        artikel_nr,
        'artikelbezeichnung':bezeichnung,
        'soll_menge':                 hole('soll_menge', '0'),
        'ist_menge':                  hole('ist_menge',  '0'),
        'reservierter_bestand_platz': '',
        'auslager_typ':               '',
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
    {'name': 'wa_nr',        'label': 'Warenausgangsnummer', 'field': 'wa_nr',        'align': 'left'},
    {'name': 'artikel_nr',   'label': 'Artikel Nr.',         'field': 'artikel_nr',   'align': 'left'},
    {'name': 'zustand',      'label': 'Zustand',             'field': 'zustand',      'align': 'left'},
    {'name': 'soll_menge',   'label': 'Soll-Menge',          'field': 'soll_menge',   'align': 'right'},
    {'name': 'ist_menge',    'label': 'Ist-Menge',           'field': 'ist_menge',    'align': 'right'},
]


# ---------------------------------------------------------------------------
# Dialog: Warenausgänge importieren (CSV / XLSX)
# ---------------------------------------------------------------------------
def dialog_warenausgang_importieren(zeilen: list, tabelle, zaehler_label):
    vorschau_zeilen: list = []

    with ui.dialog() as dialog, ui.card().style('width: 820px; max-width: 96vw'):
        ui.label('Warenausgänge importieren').classes('text-lg font-bold mb-2')

        with ui.row().classes('items-start gap-3 mb-4').style(
            'background:#f0f9ff; border:1px solid #bae6fd; border-radius:12px; padding:14px'
        ):
            ui.icon('info').style('color:#0284c7; font-size:20px; margin-top:2px')
            with ui.column().classes('gap-1'):
                ui.label('Unterstützte Formate: CSV (Semikolon) und XLSX').classes('text-sm font-semibold text-slate-700')
                ui.label('Erste Zeile muss die Spaltennamen enthalten.').classes('text-sm text-slate-500')
                ui.label('Pflichtfelder: wa_nr, artikel_nr').classes('text-sm text-slate-500')
                ui.label(f'Kopfzeile: {CSV_VORLAGE_KOPFZEILE}').classes('text-xs text-slate-400').style('word-break:break-all')
                ui.button(
                    'CSV-Vorlage herunterladen', icon='download',
                    on_click=lambda: speichere_csv_vorlage(CSV_VORLAGE_KOPFZEILE, 'vorlage_warenausgang.csv')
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
                        row_key='wa_nr',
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
            vorhandene_nummern = {z.get('wa_nr') for z in zeilen}
            neu = uebersprungen = 0
            for vz in vorschau_zeilen:
                if vz['wa_nr'] in vorhandene_nummern:
                    uebersprungen += 1
                else:
                    zeilen.append(vz)
                    db.anlege_warenausgang(vz)
                    vorhandene_nummern.add(vz['wa_nr'])
                    neu += 1
            tabelle.rows = zeilen
            tabelle.update()
            zaehler_label.set_text(str(len(zeilen)))
            dialog.close()
            meldung = f'{neu} Warenausgang/Warenausgänge importiert.'
            if uebersprungen:
                meldung += f' {uebersprungen} übersprungen (doppelte Warenausgangsnummer).'
            ui.notify(meldung, type='positive')

        with ui.row().classes('justify-end gap-2 mt-4 w-full'):
            ui.button('Abbrechen', on_click=dialog.close).props('flat')
            ui.button('Importieren', icon='upload', on_click=importieren_bestaetigen).props('color=teal')

    dialog.open()


# ---------------------------------------------------------------------------
# Hauptinhalt der Warenausgang-Seite
# ---------------------------------------------------------------------------
def erstelle_warenausgang_seite():
    zeilen  = db.lade_warenausgang()
    auswahl = {'zeile': None}

    ui.label('Warenausgang').classes('seiten-titel')
    ui.label('Warenausgänge erfassen, bearbeiten und importieren.').classes('seiten-untertitel')

    with ui.column().classes('karte w-full'):

        # Statistik-Boxen
        with ui.row().classes('statistik-raster w-full'):
            with ui.column().classes('statistik-box'):
                ui.label('Warenausgänge gesamt').classes('statistik-beschriftung')
                zaehler_gesamt = ui.label(str(len(zeilen))).classes('statistik-wert')

            with ui.column().classes('statistik-box'):
                ui.label('Ausgewählt').classes('statistik-beschriftung')
                zaehler_auswahl = ui.label('–').classes('statistik-wert')

        # Werkzeugleiste
        with ui.row().classes('werkzeugleiste'):
            ui.button(
                'Anlegen', icon='add',
                on_click=lambda: dialog_warenausgang_anlegen(zeilen, tabelle, zaehler_gesamt)
            ).props('color=primary')

            ui.button(
                'Bearbeiten', icon='edit',
                on_click=lambda: dialog_warenausgang_bearbeiten(auswahl, zeilen, tabelle)
            ).props('outline')

            ui.button(
                'Löschen', icon='delete',
                on_click=lambda: dialog_warenausgang_loeschen(auswahl, zeilen, tabelle, zaehler_gesamt)
            ).props('color=negative outline')

            ui.button(
                'Importieren', icon='upload',
                on_click=lambda: dialog_warenausgang_importieren(zeilen, tabelle, zaehler_gesamt)
            ).props('color=teal')

        # Tabelle
        tabelle = ui.table(
            columns=WARENAUSGANG_SPALTEN,
            rows=zeilen,
            row_key='wa_nr',
            selection='single',
            pagination=15,
        ).classes('w-full').props('flat')

        # Leerer Zustand
        with tabelle.add_slot('no-data'):
            with ui.column().classes('items-center q-pa-xl gap-2'):
                ui.icon('output').style('font-size:48px; color:#94a3b8')
                ui.label('Noch keine Warenausgänge vorhanden').classes('text-slate-500 font-semibold')
                ui.label('Erfasse einen neuen Warenausgang über „Anlegen".').classes('text-slate-400 text-sm')

        # Auswahl-Ereignis
        def bei_auswahl(ereignis):
            ausgewaehlte = ereignis.args.get('rows', [])
            auswahl['zeile'] = ausgewaehlte[0] if ausgewaehlte else None
            zaehler_auswahl.set_text(
                auswahl['zeile'].get('wa_nr', '–') if auswahl['zeile'] else '–'
            )

        tabelle.on('selection', bei_auswahl)

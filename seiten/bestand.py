import csv
import io
from decimal import Decimal, InvalidOperation

import datenbank as db
from csv_export import speichere_csv_vorlage
import openpyxl
from nicegui import ui

# ---------------------------------------------------------------------------
# Spaltendefinition der Bestandstabelle
# ---------------------------------------------------------------------------
BESTAND_SPALTEN = [
    {'name': 'platz',            'label': 'Platz',             'field': 'platz',            'align': 'left', 'sortable': True},
    {'name': 'artikel_nr',       'label': 'Artikel Nr.',       'field': 'artikel_nr',       'align': 'left', 'sortable': True},
    {'name': 'bezeichnung',      'label': 'Bezeichnung',       'field': 'bezeichnung',      'align': 'left'},
    {'name': 'nve',              'label': 'NVE',               'field': 'nve',              'align': 'left'},
    {'name': 'menge',            'label': 'Menge',             'field': 'menge',            'align': 'left', 'sortable': True},
    {'name': 'iso_einheit',      'label': 'ISO-Einheit',       'field': 'iso_einheit',      'align': 'left'},
    {'name': 'zustand',          'label': 'Zustand',           'field': 'zustand',          'align': 'left', 'sortable': True},
    {'name': 'transport_knz',    'label': 'Transport-KNZ',     'field': 'transport_knz',    'align': 'left'},
    {'name': 'kommissionier_knz','label': 'Kommissionier-KNZ', 'field': 'kommissionier_knz','align': 'left'},
    {'name': 'auslager_knz',     'label': 'Auslager-KNZ',      'field': 'auslager_knz',     'align': 'left'},
]

ISO_EINHEITEN  = ['STK', 'KG', 'PAL', 'KRT', 'PCK']
KNZ_OPTIONEN   = ['N', 'J']
ZUSTAND_OPTIONEN = ['0 – verfügbar', '1 – Strategiert', '2 – Gesperrt']
ZUSTAND_WERTE  = {
    '0 – verfügbar':  '0 – verfügbar',
    '1 – Strategiert':'1 – Strategiert',
    '2 – Gesperrt':   '2 – Gesperrt',
}

CSV_VORLAGE_KOPFZEILE = 'platz;artikel_nr;bezeichnung;nve;menge;iso_einheit;zustand;transport_knz;kommissionier_knz;auslager_knz'
PFLICHTFELDER = {'platz', 'artikel_nr'}


def _uebernehme_artikelwerte(artikel_nr: str, bezeichnungsfeld, iso_feld=None) -> bool:
    artikel = db.finde_artikel_nach_nummer(artikel_nr)
    if not artikel:
        bezeichnungsfeld.set_value('')
        return False
    bezeichnungsfeld.set_value(str(artikel.get('bezeichnung', '') or ''))
    if iso_feld is not None and artikel.get('iso_einheit'):
        iso_feld.set_value(str(artikel.get('iso_einheit')))
    return True


# ---------------------------------------------------------------------------
# Dialog: Bestandseintrag anlegen
# ---------------------------------------------------------------------------
def dialog_bestand_anlegen(zeilen: list, tabelle, zaehler_label):
    with ui.dialog() as dialog, ui.card().style('width: 680px; max-width: 95vw'):
        ui.label('Neuen Bestandseintrag anlegen').classes('text-lg font-bold mb-4')

        artikel_optionen = db.hole_artikel_optionen()

        with ui.row().classes('w-full gap-2'):
            eingabe_platz      = ui.input('Platz').classes('flex-1').props('placeholder="10-10-100-01"')
            eingabe_artikel_nr = ui.select(
                artikel_optionen,
                label='Artikel Nr.',
                on_change=lambda e: _uebernehme_artikelwerte(e.value, eingabe_bezeichnung, eingabe_iso_einheit),
            ).classes('flex-1').props('use-input input-debounce=0')

        eingabe_bezeichnung = ui.input('Bezeichnung').classes('w-full').props('readonly')
        eingabe_nve         = ui.input('NVE').classes('w-full')

        with ui.row().classes('w-full gap-2'):
            eingabe_menge       = ui.input('Menge').classes('flex-1').props('type=number')
            eingabe_iso_einheit = ui.select(ISO_EINHEITEN, label='ISO-Einheit', value='STK').classes('flex-1')

        eingabe_zustand = ui.select(
            ZUSTAND_OPTIONEN, label='Zustand', value='0 – verfügbar'
        ).classes('w-full')

        with ui.row().classes('w-full gap-2'):
            eingabe_transport_knz    = ui.select(KNZ_OPTIONEN, label='Transport-KNZ',     value='N').classes('flex-1')
            eingabe_kommissionier_knz = ui.select(KNZ_OPTIONEN, label='Kommissionier-KNZ', value='N').classes('flex-1')
            eingabe_auslager_knz     = ui.select(KNZ_OPTIONEN, label='Auslager-KNZ',      value='N').classes('flex-1')

        if not artikel_optionen:
            ui.label(
                'Noch keine Artikel vorhanden. Bitte zuerst Artikel in den Stammdaten anlegen oder importieren.'
            ).classes('text-sm text-amber-600')

        def speichern():
            if not str(eingabe_platz.value or '').strip():
                ui.notify('Bitte einen Platz eingeben.', type='warning')
                return
            artikel_nr = str(eingabe_artikel_nr.value or '').strip()
            if not artikel_nr:
                ui.notify('Bitte eine Artikel Nr. auswÃ¤hlen.', type='warning')
                return
            if not _uebernehme_artikelwerte(artikel_nr, eingabe_bezeichnung, eingabe_iso_einheit):
                ui.notify('Die Artikel Nr. wurde nicht in den Artikelstammdaten gefunden.', type='warning')
                return
            neue_zeile = {
                'platz':             str(eingabe_platz.value).strip(),
                'artikel_nr':        artikel_nr,
                'bezeichnung':       eingabe_bezeichnung.value,
                'nve':               eingabe_nve.value,
                'menge':             str(eingabe_menge.value or '0'),
                'iso_einheit':       eingabe_iso_einheit.value or 'STK',
                'zustand':           eingabe_zustand.value or '0 – verfügbar',
                'transport_knz':     eingabe_transport_knz.value or 'N',
                'kommissionier_knz': eingabe_kommissionier_knz.value or 'N',
                'auslager_knz':      eingabe_auslager_knz.value or 'N',
            }
            zeilen.append(neue_zeile)
            neue_zeile['id'] = db.anlege_bestand(neue_zeile)
            tabelle.rows = zeilen
            tabelle.update()
            zaehler_label.set_text(str(len(zeilen)))
            dialog.close()
            ui.notify(f'Bestandseintrag für Platz „{eingabe_platz.value}" angelegt.', type='positive')

        with ui.row().classes('justify-end gap-2 mt-6 w-full'):
            ui.button('Abbrechen', on_click=dialog.close).props('flat')
            ui.button('Speichern', icon='save', on_click=speichern).props('color=primary')

    dialog.open()


# ---------------------------------------------------------------------------
# Dialog: Bestandseintrag bearbeiten
# ---------------------------------------------------------------------------
def dialog_bestand_bearbeiten(auswahl: dict, zeilen: list, tabelle):
    if not auswahl['zeile']:
        ui.notify('Bitte zuerst einen Eintrag auswählen.', type='warning')
        return
    snapshot = auswahl['zeile']
    zeile = next((z for z in zeilen if z.get('platz') == snapshot.get('platz') and z.get('artikel_nr') == snapshot.get('artikel_nr')), None)
    if not zeile:
        ui.notify('Bestandseintrag nicht gefunden.', type='negative')
        return

    with ui.dialog() as dialog, ui.card().style('width: 680px; max-width: 95vw'):
        ui.label('Bestandseintrag bearbeiten').classes('text-lg font-bold mb-4')

        artikel_optionen = db.hole_artikel_optionen()
        aktueller_artikel = str(zeile.get('artikel_nr', '')).strip()
        if aktueller_artikel and aktueller_artikel not in artikel_optionen:
            artikel_optionen.append(aktueller_artikel)

        with ui.row().classes('w-full gap-2'):
            eingabe_platz      = ui.input('Platz',       value=zeile.get('platz', '')).classes('flex-1')
            eingabe_artikel_nr = ui.select(
                artikel_optionen,
                label='Artikel Nr.',
                value=zeile.get('artikel_nr', ''),
                on_change=lambda e: _uebernehme_artikelwerte(e.value, eingabe_bezeichnung, eingabe_iso_einheit),
            ).classes('flex-1').props('use-input input-debounce=0')

        eingabe_bezeichnung = ui.input('Bezeichnung', value=zeile.get('bezeichnung', '')).classes('w-full').props('readonly')
        eingabe_nve         = ui.input('NVE',         value=zeile.get('nve', '')).classes('w-full')

        with ui.row().classes('w-full gap-2'):
            eingabe_menge       = ui.input('Menge',       value=zeile.get('menge', '0')).classes('flex-1').props('type=number')
            eingabe_iso_einheit = ui.select(ISO_EINHEITEN, label='ISO-Einheit', value=zeile.get('iso_einheit', 'STK')).classes('flex-1')

        eingabe_zustand = ui.select(
            ZUSTAND_OPTIONEN, label='Zustand', value=zeile.get('zustand', '0 – verfügbar')
        ).classes('w-full')

        with ui.row().classes('w-full gap-2'):
            eingabe_transport_knz    = ui.select(KNZ_OPTIONEN, label='Transport-KNZ',     value=zeile.get('transport_knz', 'N')).classes('flex-1')
            eingabe_kommissionier_knz = ui.select(KNZ_OPTIONEN, label='Kommissionier-KNZ', value=zeile.get('kommissionier_knz', 'N')).classes('flex-1')
            eingabe_auslager_knz     = ui.select(KNZ_OPTIONEN, label='Auslager-KNZ',      value=zeile.get('auslager_knz', 'N')).classes('flex-1')

        if not artikel_optionen:
            ui.label(
                'Noch keine Artikel vorhanden. Bitte zuerst Artikel in den Stammdaten anlegen oder importieren.'
            ).classes('text-sm text-amber-600')

        _uebernehme_artikelwerte(zeile.get('artikel_nr', ''), eingabe_bezeichnung, eingabe_iso_einheit)

        def speichern():
            artikel_nr = str(eingabe_artikel_nr.value or '').strip()
            if not artikel_nr:
                ui.notify('Bitte eine Artikel Nr. auswÃ¤hlen.', type='warning')
                return
            if not _uebernehme_artikelwerte(artikel_nr, eingabe_bezeichnung, eingabe_iso_einheit):
                ui.notify('Die Artikel Nr. wurde nicht in den Artikelstammdaten gefunden.', type='warning')
                return
            zeile.update({
                'platz':             str(eingabe_platz.value).strip(),
                'artikel_nr':        artikel_nr,
                'bezeichnung':       eingabe_bezeichnung.value,
                'nve':               eingabe_nve.value,
                'menge':             str(eingabe_menge.value or '0'),
                'iso_einheit':       eingabe_iso_einheit.value or 'STK',
                'zustand':           eingabe_zustand.value or '0 – verfügbar',
                'transport_knz':     eingabe_transport_knz.value or 'N',
                'kommissionier_knz': eingabe_kommissionier_knz.value or 'N',
                'auslager_knz':      eingabe_auslager_knz.value or 'N',
            })
            db.aktualisiere_bestand(zeile)
            tabelle.rows = zeilen
            tabelle.update()
            dialog.close()
            ui.notify('Bestandseintrag aktualisiert.', type='positive')

        with ui.row().classes('justify-end gap-2 mt-6 w-full'):
            ui.button('Abbrechen', on_click=dialog.close).props('flat')
            ui.button('Speichern', icon='save', on_click=speichern).props('color=primary')

    dialog.open()


# ---------------------------------------------------------------------------
# Dialog: Bestandseintrag löschen
# ---------------------------------------------------------------------------
def dialog_bestand_loeschen(auswahl: dict, zeilen: list, tabelle, zaehler_label):
    if not auswahl['zeile']:
        ui.notify('Bitte zuerst einen Eintrag auswählen.', type='warning')
        return
    snapshot = auswahl['zeile']
    original = next((z for z in zeilen if z.get('platz') == snapshot.get('platz') and z.get('artikel_nr') == snapshot.get('artikel_nr')), None)
    if not original:
        ui.notify('Bestandseintrag nicht gefunden.', type='negative')
        return

    with ui.dialog() as dialog, ui.card().classes('w-80'):
        ui.label('Bestandseintrag löschen').classes('text-lg font-bold mb-2')
        ui.label(
            f'Platz {original.get("platz", "?")} / Artikel {original.get("artikel_nr", "?")} wirklich löschen?'
        ).classes('text-slate-600 mb-4')

        def bestaetigen():
            db.loesche_bestand(original.get('id'))
            zeilen.remove(original)
            auswahl['zeile'] = None
            tabelle.rows = zeilen
            tabelle.update()
            zaehler_label.set_text(str(len(zeilen)))
            dialog.close()
            ui.notify('Bestandseintrag gelöscht.', type='positive')

        with ui.row().classes('justify-end gap-2 w-full'):
            ui.button('Abbrechen', on_click=dialog.close).props('flat')
            ui.button('Löschen', icon='delete', on_click=bestaetigen).props('color=negative')

    dialog.open()


# ---------------------------------------------------------------------------
# Import-Hilfsfunktionen
# ---------------------------------------------------------------------------
def _normalisiere_identifikator(wert) -> str:
    text = str(wert or '').strip()
    if not text:
        return ''

    text_kompakt = text.replace(' ', '')
    bereinigt = text_kompakt.replace('e', '').replace('E', '').replace('.', '').replace('+', '').replace('-', '')
    if not bereinigt.isdigit():
        return text

    if 'e' in text_kompakt.lower():
        try:
            dezimalwert = Decimal(text_kompakt)
            return format(dezimalwert.quantize(Decimal('1')), 'f')
        except (InvalidOperation, ValueError):
            return text

    if text_kompakt.endswith('.0'):
        return text_kompakt[:-2]

    return text


def _zeile_aus_dict(rohdaten: dict) -> dict:
    def hole(key: str, standard: str = '') -> str:
        return str(rohdaten.get(key, standard) or standard).strip()
    return {
        'platz':             hole('platz'),
        'artikel_nr':        hole('artikel_nr'),
        'bezeichnung':       hole('bezeichnung'),
        'nve':               _normalisiere_identifikator(rohdaten.get('nve', '')),
        'menge':             hole('menge', '0'),
        'iso_einheit':       hole('iso_einheit', 'STK'),
        'zustand':           hole('zustand', '0 – verfügbar'),
        'transport_knz':     hole('transport_knz', 'N'),
        'kommissionier_knz': hole('kommissionier_knz', 'N'),
        'auslager_knz':      hole('auslager_knz', 'N'),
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
    {'name': 'platz',       'label': 'Platz',       'field': 'platz',       'align': 'left'},
    {'name': 'artikel_nr',  'label': 'Artikel Nr.', 'field': 'artikel_nr',  'align': 'left'},
    {'name': 'bezeichnung', 'label': 'Bezeichnung', 'field': 'bezeichnung', 'align': 'left'},
    {'name': 'menge',       'label': 'Menge',       'field': 'menge',       'align': 'left'},
    {'name': 'zustand',     'label': 'Zustand',     'field': 'zustand',     'align': 'left'},
]


# ---------------------------------------------------------------------------
# Dialog: Bestand importieren (CSV / XLSX)
# ---------------------------------------------------------------------------
def dialog_bestand_importieren(zeilen: list, tabelle, zaehler_label):
    vorschau_zeilen: list = []

    with ui.dialog() as dialog, ui.card().style('width: 820px; max-width: 96vw'):
        ui.label('Bestand importieren').classes('text-lg font-bold mb-2')

        with ui.row().classes('items-start gap-3 mb-4').style(
            'background:#f0f9ff; border:1px solid #bae6fd; border-radius:12px; padding:14px'
        ):
            ui.icon('info').style('color:#0284c7; font-size:20px; margin-top:2px')
            with ui.column().classes('gap-1'):
                ui.label('Unterstützte Formate: CSV (Semikolon) und XLSX').classes('text-sm font-semibold text-slate-700')
                ui.label('Erste Zeile muss die Spaltennamen enthalten.').classes('text-sm text-slate-500')
                ui.label('Pflichtfelder: platz, artikel_nr').classes('text-sm text-slate-500')
                ui.label(f'Kopfzeile: {CSV_VORLAGE_KOPFZEILE}').classes('text-xs text-slate-400').style('word-break:break-all')
                ui.button(
                    'CSV-Vorlage herunterladen', icon='download',
                    on_click=lambda: speichere_csv_vorlage(CSV_VORLAGE_KOPFZEILE, 'vorlage_bestand.csv')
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
                        row_key='platz',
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
            # Kombination aus Platz + Artikel Nr. als Schlüssel
            vorhandene = {(z.get('platz'), z.get('artikel_nr')) for z in zeilen}
            neu = uebersprungen = 0
            for vz in vorschau_zeilen:
                schluessel = (vz['platz'], vz['artikel_nr'])
                if schluessel in vorhandene:
                    uebersprungen += 1
                else:
                    zeilen.append(vz)
                    vz['id'] = db.anlege_bestand(vz)
                    vorhandene.add(schluessel)
                    neu += 1
            tabelle.rows = zeilen
            tabelle.update()
            zaehler_label.set_text(str(len(zeilen)))
            dialog.close()
            meldung = f'{neu} Eintrag/Einträge importiert.'
            if uebersprungen:
                meldung += f' {uebersprungen} übersprungen (gleicher Platz + Artikel Nr.).'
            ui.notify(meldung, type='positive')

        with ui.row().classes('justify-end gap-2 mt-4 w-full'):
            ui.button('Abbrechen', on_click=dialog.close).props('flat')
            ui.button('Importieren', icon='upload', on_click=importieren_bestaetigen).props('color=teal')

    dialog.open()


# ---------------------------------------------------------------------------
# Hauptinhalt der Bestand-Seite
# ---------------------------------------------------------------------------
def erstelle_bestand_seite():
    zeilen  = db.lade_bestand()
    auswahl = {'zeile': None}

    ui.label('Bestand').classes('seiten-titel')
    ui.label('Gesamter Lagerbestand – alle Plätze und Artikel auf einen Blick.').classes('seiten-untertitel')

    with ui.column().classes('karte w-full'):

        # Statistik-Boxen
        with ui.row().classes('statistik-raster w-full'):
            with ui.column().classes('statistik-box'):
                ui.label('Einträge gesamt').classes('statistik-beschriftung')
                zaehler_gesamt = ui.label(str(len(zeilen))).classes('statistik-wert')

            with ui.column().classes('statistik-box'):
                ui.label('Ausgewählt').classes('statistik-beschriftung')
                zaehler_auswahl = ui.label('–').classes('statistik-wert')

        # Werkzeugleiste
        with ui.row().classes('werkzeugleiste'):
            ui.button(
                'Anlegen', icon='add',
                on_click=lambda: dialog_bestand_anlegen(zeilen, tabelle, zaehler_gesamt)
            ).props('color=primary')

            ui.button(
                'Bearbeiten', icon='edit',
                on_click=lambda: dialog_bestand_bearbeiten(auswahl, zeilen, tabelle)
            ).props('outline')

            ui.button(
                'Löschen', icon='delete',
                on_click=lambda: dialog_bestand_loeschen(auswahl, zeilen, tabelle, zaehler_gesamt)
            ).props('color=negative outline')

            ui.button(
                'Importieren', icon='upload',
                on_click=lambda: dialog_bestand_importieren(zeilen, tabelle, zaehler_gesamt)
            ).props('color=teal')

        # Tabelle
        tabelle = ui.table(
            columns=BESTAND_SPALTEN,
            rows=zeilen,
            row_key='platz',
            selection='single',
            pagination=15,
        ).classes('w-full').props('flat')

        # Leerer Zustand
        with tabelle.add_slot('no-data'):
            with ui.column().classes('items-center q-pa-xl gap-2'):
                ui.icon('inventory').style('font-size:48px; color:#94a3b8')
                ui.label('Kein Bestand vorhanden').classes('text-slate-500 font-semibold')
                ui.label('Lege einen neuen Eintrag über „Anlegen" an oder importiere Daten.').classes('text-slate-400 text-sm')

        # Auswahl-Ereignis
        def bei_auswahl(ereignis):
            ausgewaehlte = ereignis.args.get('rows', [])
            auswahl['zeile'] = ausgewaehlte[0] if ausgewaehlte else None
            if auswahl['zeile']:
                zaehler_auswahl.set_text(
                    f"{auswahl['zeile'].get('platz', '–')} / {auswahl['zeile'].get('artikel_nr', '–')}"
                )
            else:
                zaehler_auswahl.set_text('–')

        tabelle.on('selection', bei_auswahl)

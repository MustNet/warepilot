import csv
import io

import datenbank as db
import openpyxl
from nicegui import ui

from csv_export import speichere_csv_vorlage

# ---------------------------------------------------------------------------
# Spaltendefinition der Artikeltabelle
# ---------------------------------------------------------------------------
ARTIKEL_SPALTEN = [
    {'name': 'artikel_nr',         'label': 'Artikel Nr.',           'field': 'artikel_nr',         'align': 'left', 'sortable': True},
    {'name': 'bezeichnung',        'label': 'Bezeichnung',           'field': 'bezeichnung',        'align': 'left', 'sortable': True},
    {'name': 'kurzbezeichnung',    'label': 'Kurzbezeichnung',       'field': 'kurzbezeichnung',    'align': 'left'},
    {'name': 'lagermenge',         'label': 'Lagermenge',            'field': 'lagermenge',         'align': 'right', 'sortable': True},
    {'name': 'min_menge_pal_kplatz',  'label': 'Min.Menge PAL auf KPlatz',  'field': 'min_menge_pal_kplatz',  'align': 'right'},
    {'name': 'max_menge_pal_kplatz',  'label': 'Max.Menge PAL auf KPlatz',  'field': 'max_menge_pal_kplatz',  'align': 'right'},
    {'name': 'min_menge_pal_reserve', 'label': 'Min.Menge PAL auf Reserve', 'field': 'min_menge_pal_reserve', 'align': 'right'},
    {'name': 'max_menge_pal_reserve', 'label': 'Max.Menge PAL auf Reserve', 'field': 'max_menge_pal_reserve', 'align': 'right'},
    {'name': 'menge_palette',      'label': 'Menge auf Palette',     'field': 'menge_palette',      'align': 'right'},
    {'name': 'iso_einheit',        'label': 'ISO-Einheit',           'field': 'iso_einheit',        'align': 'left'},
    {'name': 'angelegt_von',       'label': 'Angelegt von',          'field': 'angelegt_von',       'align': 'left'},
    {'name': 'geaendert_von',      'label': 'Geändert von',          'field': 'geaendert_von',      'align': 'left'},
]

# Beispiel-ISO-Einheiten zur Auswahl im Dialog
ISO_EINHEITEN = ['STK', 'KG', 'PAL', 'KRT', 'PCK']


# ---------------------------------------------------------------------------
# Hilfsfunktion: Zahlenfeld (nur positive Zahlen)
# ---------------------------------------------------------------------------
def zahlenfeld(bezeichnung: str, wert: str = '0') -> ui.input:
    feld = ui.input(bezeichnung, value=wert).classes('w-full')
    feld.props('type=number min=0')
    return feld


# ---------------------------------------------------------------------------
# Dialog: Artikel anlegen
# ---------------------------------------------------------------------------
def dialog_artikel_anlegen(zeilen: list, tabelle, zaehler_label):
    with ui.dialog() as dialog, ui.card().style('width: 700px; max-width: 95vw'):
        ui.label('Neuen Artikel anlegen').classes('text-lg font-bold mb-4')

        # Zwei Spalten nebeneinander
        with ui.row().classes('w-full gap-4'):
            with ui.column().classes('flex-1'):
                ui.label('Grunddaten').classes('text-sm font-semibold text-slate-500 mb-1')
                eingabe_nr            = ui.input('Artikel Nr.').classes('w-full')
                eingabe_bezeichnung   = ui.input('Bezeichnung').classes('w-full')
                eingabe_kurz          = ui.input('Kurzbezeichnung').classes('w-full')
                eingabe_iso           = ui.select(ISO_EINHEITEN, label='ISO-Einheit', value='STK').classes('w-full')
                eingabe_angelegt_von  = ui.input('Angelegt von').classes('w-full')

            with ui.column().classes('flex-1'):
                ui.label('Mengen').classes('text-sm font-semibold text-slate-500 mb-1')
                with ui.column().classes('w-full gap-0'):
                    ui.label('Lagermenge').classes('text-xs text-slate-400 mt-2')
                    ui.label('0').classes('text-sm text-slate-400 italic').style(
                        'padding: 6px 0; border-bottom: 1px solid #e2e8f0'
                    ).tooltip('Wird automatisch aus dem Bestand berechnet')
                eingabe_min_pal_kplatz    = zahlenfeld('Min.Menge PAL auf KPlatz')
                eingabe_max_pal_kplatz    = zahlenfeld('Max.Menge PAL auf KPlatz')
                eingabe_min_pal_reserve   = zahlenfeld('Min.Menge PAL auf Reserve')
                eingabe_max_pal_reserve   = zahlenfeld('Max.Menge PAL auf Reserve')
                eingabe_menge_palette     = zahlenfeld('Menge auf Palette')

        def speichern():
            if not eingabe_nr.value.strip():
                ui.notify('Bitte eine Artikel Nr. eingeben.', type='warning')
                return
            neue_zeile = {
                'artikel_nr':            eingabe_nr.value.strip(),
                'bezeichnung':           eingabe_bezeichnung.value,
                'kurzbezeichnung':       eingabe_kurz.value,
                'lagermenge':            '0',
                'min_menge_pal_kplatz':  eingabe_min_pal_kplatz.value or '0',
                'max_menge_pal_kplatz':  eingabe_max_pal_kplatz.value or '0',
                'min_menge_pal_reserve': eingabe_min_pal_reserve.value or '0',
                'max_menge_pal_reserve': eingabe_max_pal_reserve.value or '0',
                'menge_palette':         eingabe_menge_palette.value or '0',
                'iso_einheit':           eingabe_iso.value,
                'angelegt_von':          eingabe_angelegt_von.value,
                'geaendert_von':         '–',
            }
            zeilen.append(neue_zeile)
            db.anlege_artikel(neue_zeile)
            tabelle.rows = zeilen
            tabelle.update()
            zaehler_label.set_text(str(len(zeilen)))
            dialog.close()
            ui.notify(f'Artikel „{eingabe_bezeichnung.value}" angelegt.', type='positive')

        with ui.row().classes('justify-end gap-2 mt-6 w-full'):
            ui.button('Abbrechen', on_click=dialog.close).props('flat')
            ui.button('Speichern', icon='save', on_click=speichern).props('color=primary')

    dialog.open()


# ---------------------------------------------------------------------------
# Dialog: Artikel bearbeiten
# ---------------------------------------------------------------------------
def dialog_artikel_bearbeiten(auswahl: dict, zeilen: list, tabelle):
    if not auswahl['zeile']:
        ui.notify('Bitte zuerst einen Artikel auswählen.', type='warning')
        return
    snapshot = auswahl['zeile']
    zeile = next((z for z in zeilen if z.get('artikel_nr') == snapshot.get('artikel_nr')), None)
    if not zeile:
        ui.notify('Artikel nicht gefunden.', type='negative')
        return

    with ui.dialog() as dialog, ui.card().style('width: 700px; max-width: 95vw'):
        ui.label('Artikel bearbeiten').classes('text-lg font-bold mb-4')

        with ui.row().classes('w-full gap-4'):
            with ui.column().classes('flex-1'):
                ui.label('Grunddaten').classes('text-sm font-semibold text-slate-500 mb-1')
                eingabe_nr           = ui.input('Artikel Nr.',     value=zeile.get('artikel_nr', '')).classes('w-full')
                eingabe_bezeichnung  = ui.input('Bezeichnung',     value=zeile.get('bezeichnung', '')).classes('w-full')
                eingabe_kurz         = ui.input('Kurzbezeichnung', value=zeile.get('kurzbezeichnung', '')).classes('w-full')
                eingabe_iso          = ui.select(ISO_EINHEITEN, label='ISO-Einheit',
                                                 value=zeile.get('iso_einheit', 'STK')).classes('w-full')
                eingabe_geaendert    = ui.input('Geändert von', value=zeile.get('geaendert_von', '')).classes('w-full')

            with ui.column().classes('flex-1'):
                ui.label('Mengen').classes('text-sm font-semibold text-slate-500 mb-1')
                _lm_roh = db.hole_lagermenge_je_artikel().get(zeile.get('artikel_nr', ''), 0.0)
                lagermenge_berechnet = _lm_roh
                _lm_anzeige = str(int(_lm_roh)) if _lm_roh == int(_lm_roh) else str(_lm_roh)
                with ui.column().classes('w-full gap-0'):
                    ui.label('Lagermenge (berechnet)').classes('text-xs text-slate-400 mt-2')
                    ui.label(_lm_anzeige).classes('text-sm font-semibold text-slate-600').style(
                        'padding: 6px 0; border-bottom: 1px solid #e2e8f0'
                    ).tooltip('Wird automatisch aus dem Bestand berechnet – nicht editierbar')
                eingabe_min_pal_kplatz    = zahlenfeld('Min.Menge PAL auf KPlatz',  zeile.get('min_menge_pal_kplatz', '0'))
                eingabe_max_pal_kplatz    = zahlenfeld('Max.Menge PAL auf KPlatz',  zeile.get('max_menge_pal_kplatz', '0'))
                eingabe_min_pal_reserve   = zahlenfeld('Min.Menge PAL auf Reserve', zeile.get('min_menge_pal_reserve', '0'))
                eingabe_max_pal_reserve   = zahlenfeld('Max.Menge PAL auf Reserve', zeile.get('max_menge_pal_reserve', '0'))
                eingabe_menge_palette = zahlenfeld('Menge auf Palette',     zeile.get('menge_palette', '0'))

        def speichern():
            zeile.update({
                'artikel_nr':        eingabe_nr.value.strip(),
                'bezeichnung':       eingabe_bezeichnung.value,
                'kurzbezeichnung':   eingabe_kurz.value,
                'lagermenge':        str(lagermenge_berechnet),
                'min_menge_pal_kplatz':  eingabe_min_pal_kplatz.value,
                'max_menge_pal_kplatz':  eingabe_max_pal_kplatz.value,
                'min_menge_pal_reserve': eingabe_min_pal_reserve.value,
                'max_menge_pal_reserve': eingabe_max_pal_reserve.value,
                'menge_palette':     eingabe_menge_palette.value,
                'iso_einheit':       eingabe_iso.value,
                'geaendert_von':     eingabe_geaendert.value,
            })
            db.aktualisiere_artikel(zeile)
            tabelle.rows = zeilen
            tabelle.update()
            dialog.close()
            ui.notify('Artikel aktualisiert.', type='positive')

        with ui.row().classes('justify-end gap-2 mt-6 w-full'):
            ui.button('Abbrechen', on_click=dialog.close).props('flat')
            ui.button('Speichern', icon='save', on_click=speichern).props('color=primary')

    dialog.open()


# ---------------------------------------------------------------------------
# Dialog: Artikel löschen (mit Bestätigung)
# ---------------------------------------------------------------------------
def dialog_artikel_loeschen(auswahl: dict, zeilen: list, tabelle, zaehler_label):
    if not auswahl['zeile']:
        ui.notify('Bitte zuerst einen Artikel auswählen.', type='warning')
        return
    snapshot = auswahl['zeile']
    original = next((z for z in zeilen if z.get('artikel_nr') == snapshot.get('artikel_nr')), None)
    if not original:
        ui.notify('Artikel nicht gefunden.', type='negative')
        return

    with ui.dialog() as dialog, ui.card().classes('w-80'):
        ui.label('Artikel löschen').classes('text-lg font-bold mb-2')
        ui.label(
            f'Soll der Artikel „{original.get("bezeichnung", "?")}" wirklich gelöscht werden?'
        ).classes('text-slate-600 mb-4')

        def bestaetigen():
            db.loesche_artikel(original.get('artikel_nr', ''))
            zeilen.remove(original)
            auswahl['zeile'] = None
            tabelle.rows = zeilen
            tabelle.update()
            zaehler_label.set_text(str(len(zeilen)))
            dialog.close()
            ui.notify('Artikel gelöscht.', type='positive')

        with ui.row().classes('justify-end gap-2 w-full'):
            ui.button('Abbrechen', on_click=dialog.close).props('flat')
            ui.button('Löschen', icon='delete', on_click=bestaetigen).props('color=negative')

    dialog.open()


# ---------------------------------------------------------------------------
# Dialog: Artikel importieren (CSV)
# ---------------------------------------------------------------------------
# Erwartetes CSV-Format (Trennzeichen: Semikolon):
#   artikel_nr;bezeichnung;kurzbezeichnung;lagermenge;min_menge_kplatz;
#   max_menge_kplatz;min_menge_reserve;max_menge_reserve;menge_palette;
#   iso_einheit;angelegt_von;geaendert_von

CSV_VORLAGE_KOPFZEILE = (
    'artikel_nr;bezeichnung;kurzbezeichnung;lagermenge;'
    'min_menge_pal_kplatz;max_menge_pal_kplatz;min_menge_pal_reserve;'
    'max_menge_pal_reserve;menge_palette;iso_einheit;angelegt_von;geaendert_von'
)

PFLICHTFELDER = {'artikel_nr', 'bezeichnung'}


def _zeile_aus_dict(rohdaten: dict) -> dict:
    """Wandelt eine Rohdaten-Zeile (CSV oder XLSX) in ein Artikel-Dictionary um."""
    def hole(key: str, standard: str = '0') -> str:
        return str(rohdaten.get(key, standard) or standard).strip()
    return {
        'artikel_nr':            hole('artikel_nr', ''),
        'bezeichnung':           hole('bezeichnung', ''),
        'kurzbezeichnung':       hole('kurzbezeichnung', ''),
        'lagermenge':            hole('lagermenge'),
        'min_menge_pal_kplatz':  hole('min_menge_pal_kplatz'),
        'max_menge_pal_kplatz':  hole('max_menge_pal_kplatz'),
        'min_menge_pal_reserve': hole('min_menge_pal_reserve'),
        'max_menge_pal_reserve': hole('max_menge_pal_reserve'),
        'menge_palette':         hole('menge_palette'),
        'iso_einheit':           hole('iso_einheit', 'STK'),
        'angelegt_von':          hole('angelegt_von', ''),
        'geaendert_von':         hole('geaendert_von', '–'),
    }


def _lese_csv(inhalt_bytes: bytes) -> list[dict]:
    """Liest eine CSV-Datei (Semikolon-getrennt) und gibt Zeilen zurück."""
    text  = inhalt_bytes.decode('utf-8-sig')
    leser = csv.DictReader(io.StringIO(text), delimiter=';')
    fehlende = PFLICHTFELDER - set(leser.fieldnames or [])
    if fehlende:
        raise ValueError(f'Fehlende Pflichtfelder: {", ".join(sorted(fehlende))}')
    return [_zeile_aus_dict(z) for z in leser]


def _lese_xlsx(inhalt_bytes: bytes) -> list[dict]:
    """Liest eine XLSX-Datei und gibt Zeilen zurück (erste Zeile = Kopfzeile)."""
    arbeitsmappe = openpyxl.load_workbook(io.BytesIO(inhalt_bytes), read_only=True, data_only=True)
    tabellenblatt = arbeitsmappe.active
    zeilen_iter = iter(tabellenblatt.rows)
    kopfzeile = [str(z.value or '').strip() for z in next(zeilen_iter)]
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
    {'name': 'artikel_nr',  'label': 'Artikel Nr.', 'field': 'artikel_nr',  'align': 'left'},
    {'name': 'bezeichnung', 'label': 'Bezeichnung', 'field': 'bezeichnung', 'align': 'left'},
    {'name': 'lagermenge',  'label': 'Lagermenge',  'field': 'lagermenge',  'align': 'right'},
    {'name': 'iso_einheit', 'label': 'ISO-Einheit', 'field': 'iso_einheit', 'align': 'left'},
    {'name': 'angelegt_von','label': 'Angelegt von','field': 'angelegt_von','align': 'left'},
]


def dialog_artikel_importieren(zeilen: list, tabelle, zaehler_label):
    vorschau_zeilen: list = []

    with ui.dialog() as dialog, ui.card().style('width: 820px; max-width: 96vw'):
        ui.label('Artikel importieren').classes('text-lg font-bold mb-2')

        # Hinweis-Box
        with ui.row().classes('items-start gap-3 mb-4').style(
            'background:#f0f9ff; border:1px solid #bae6fd; border-radius:12px; padding:14px'
        ):
            ui.icon('info').style('color:#0284c7; font-size:20px; margin-top:2px')
            with ui.column().classes('gap-1'):
                ui.label('Unterstützte Formate: CSV (Semikolon) und XLSX').classes('text-sm font-semibold text-slate-700')
                ui.label('Erste Zeile muss die Spaltennamen enthalten.').classes('text-sm text-slate-500')
                ui.label('Pflichtfelder: artikel_nr, bezeichnung').classes('text-sm text-slate-500')
                ui.label(f'Kopfzeile: {CSV_VORLAGE_KOPFZEILE}').classes('text-xs text-slate-400').style('word-break:break-all')
                ui.button(
                    'CSV-Vorlage herunterladen', icon='download',
                    on_click=lambda: speichere_csv_vorlage(CSV_VORLAGE_KOPFZEILE, 'vorlage_artikel.csv')
                ).props('flat dense color=primary').classes('mt-1 self-start')

        ergebnis_label    = ui.label('').classes('text-sm mb-1')
        vorschau_container = ui.column().classes('w-full')

        async def datei_verarbeiten(ereignis):
            """NiceGUI 3.x: ereignis.file ist ein async FileUpload-Objekt."""
            vorschau_zeilen.clear()
            vorschau_container.clear()
            ergebnis_label.set_text('')

            try:
                dateiname  = ereignis.file.name.lower()
                rohbytes   = await ereignis.file.read()   # async read

                if dateiname.endswith('.xlsx'):
                    gelesene_zeilen = _lese_xlsx(rohbytes)
                    format_text = 'XLSX'
                elif dateiname.endswith('.csv'):
                    gelesene_zeilen = _lese_csv(rohbytes)
                    format_text = 'CSV'
                else:
                    ergebnis_label.set_text('Ungültiges Dateiformat. Bitte CSV oder XLSX wählen.')
                    return

                if not gelesene_zeilen:
                    ergebnis_label.set_text('Die Datei enthält keine Datenzeilen.')
                    return

                vorschau_zeilen.extend(gelesene_zeilen)
                ergebnis_label.set_text(f'{len(vorschau_zeilen)} Zeile(n) aus {format_text} erkannt – Vorschau:')
                ergebnis_label.style('color:#16a34a; font-weight:600')

                with vorschau_container:
                    ui.table(
                        columns=VORSCHAU_SPALTEN,
                        rows=vorschau_zeilen[:10],
                        row_key='artikel_nr',
                    ).classes('w-full').props('flat dense')
                    if len(vorschau_zeilen) > 10:
                        ui.label(f'… und {len(vorschau_zeilen) - 10} weitere Zeile(n)').classes('text-xs text-slate-400 mt-1')

            except Exception as fehler:
                ergebnis_label.set_text(f'Fehler: {fehler}')

        ui.upload(
            label='CSV- oder XLSX-Datei auswählen',
            on_upload=datei_verarbeiten,
            auto_upload=True,
        ).props('accept=".csv,.xlsx" flat bordered').classes('w-full mb-3')

        def importieren_bestaetigen():
            if not vorschau_zeilen:
                ui.notify('Bitte zuerst eine Datei hochladen.', type='warning')
                return
            vorhandene_nummern = {z.get('artikel_nr') for z in zeilen}
            neu = uebersprungen = 0
            for vz in vorschau_zeilen:
                if vz['artikel_nr'] in vorhandene_nummern:
                    uebersprungen += 1
                else:
                    zeilen.append(vz)
                    db.anlege_artikel(vz)
                    vorhandene_nummern.add(vz['artikel_nr'])
                    neu += 1
            tabelle.rows = zeilen
            tabelle.update()
            zaehler_label.set_text(str(len(zeilen)))
            dialog.close()
            meldung = f'{neu} Artikel importiert.'
            if uebersprungen:
                meldung += f' {uebersprungen} übersprungen (doppelte Artikel Nr.).'
            ui.notify(meldung, type='positive')

        with ui.row().classes('justify-end gap-2 mt-4 w-full'):
            ui.button('Abbrechen', on_click=dialog.close).props('flat')
            ui.button('Importieren', icon='upload', on_click=importieren_bestaetigen).props('color=teal')

    dialog.open()


# ---------------------------------------------------------------------------
# Hauptinhalt der Artikel-Seite
# ---------------------------------------------------------------------------
def erstelle_artikel_seite():
    zeilen  = db.lade_artikel()
    auswahl = {'zeile': None}

    # Lagermenge aus Bestandstabelle berechnen und in jede Zeile schreiben
    lagermengen = db.hole_lagermenge_je_artikel()
    for z in zeilen:
        menge = lagermengen.get(z.get('artikel_nr', ''), 0.0)
        z['lagermenge'] = str(int(menge)) if menge == int(menge) else str(menge)

    # Seitentitel
    ui.label('Artikel').classes('seiten-titel')
    ui.label('Artikelstammdaten verwalten, anlegen und bearbeiten.').classes('seiten-untertitel')

    with ui.column().classes('karte w-full'):

        # Statistik-Boxen
        with ui.row().classes('statistik-raster w-full'):
            with ui.column().classes('statistik-box'):
                ui.label('Artikel gesamt').classes('statistik-beschriftung')
                zaehler_gesamt = ui.label(str(len(zeilen))).classes('statistik-wert')

            with ui.column().classes('statistik-box'):
                ui.label('Ausgewählt').classes('statistik-beschriftung')
                zaehler_auswahl = ui.label('–').classes('statistik-wert')

        # Werkzeugleiste
        with ui.row().classes('werkzeugleiste'):
            ui.button(
                'Anlegen', icon='add',
                on_click=lambda: dialog_artikel_anlegen(zeilen, tabelle, zaehler_gesamt)
            ).props('color=primary')

            ui.button(
                'Bearbeiten', icon='edit',
                on_click=lambda: dialog_artikel_bearbeiten(auswahl, zeilen, tabelle)
            ).props('outline')

            ui.button(
                'Löschen', icon='delete',
                on_click=lambda: dialog_artikel_loeschen(auswahl, zeilen, tabelle, zaehler_gesamt)
            ).props('color=negative outline')

            ui.button(
                'Importieren', icon='upload',
                on_click=lambda: dialog_artikel_importieren(zeilen, tabelle, zaehler_gesamt)
            ).props('color=teal')

        # Tabelle
        tabelle = ui.table(
            columns=ARTIKEL_SPALTEN,
            rows=zeilen,
            row_key='artikel_nr',
            selection='single',
            pagination=15,
        ).classes('w-full').props('flat')

        # Leerer Zustand
        with tabelle.add_slot('no-data'):
            with ui.column().classes('items-center q-pa-xl gap-2'):
                ui.icon('inventory_2').style('font-size:48px; color:#94a3b8')
                ui.label('Noch keine Artikel vorhanden').classes('text-slate-500 font-semibold')
                ui.label('Lege einen neuen Artikel über „Anlegen" an.').classes('text-slate-400 text-sm')

        # Auswahl-Ereignis
        def bei_auswahl(ereignis):
            ausgewaehlte = ereignis.args.get('rows', [])
            auswahl['zeile'] = ausgewaehlte[0] if ausgewaehlte else None
            zaehler_auswahl.set_text(
                auswahl['zeile'].get('artikel_nr', '–') if auswahl['zeile'] else '–'
            )

        tabelle.on('selection', bei_auswahl)

import csv
import io

import datenbank as db
from csv_export import speichere_csv_vorlage
import openpyxl
from nicegui import ui

# ---------------------------------------------------------------------------
# Spaltendefinition der Lieferantentabelle
# ---------------------------------------------------------------------------
LIEFERANTEN_SPALTEN = [
    {'name': 'lieferanten_nr', 'label': 'Lieferantennummer', 'field': 'lieferanten_nr', 'align': 'left', 'sortable': True},
    {'name': 'name',           'label': 'Name',             'field': 'name',           'align': 'left', 'sortable': True},
    {'name': 'adresse',        'label': 'Adresse',          'field': 'adresse',        'align': 'left'},
    {'name': 'plz',            'label': 'PLZ',              'field': 'plz',            'align': 'left'},
    {'name': 'ort',            'label': 'Ort',              'field': 'ort',            'align': 'left'},
    {'name': 'land',           'label': 'Land',             'field': 'land',           'align': 'left'},
]

CSV_VORLAGE_KOPFZEILE = 'lieferanten_nr;name;adresse;plz;ort;land'
PFLICHTFELDER = {'lieferanten_nr', 'name'}


# ---------------------------------------------------------------------------
# Dialog: Lieferant anlegen
# ---------------------------------------------------------------------------
def dialog_lieferant_anlegen(zeilen: list, tabelle, zaehler_label):
    with ui.dialog() as dialog, ui.card().style('width: 600px; max-width: 95vw'):
        ui.label('Neuen Lieferanten anlegen').classes('text-lg font-bold mb-4')

        eingabe_nr      = ui.input('Lieferantennummer').classes('w-full')
        eingabe_name    = ui.input('Name').classes('w-full')
        eingabe_adresse = ui.input('Adresse').classes('w-full')

        with ui.row().classes('w-full gap-2'):
            eingabe_plz = ui.input('PLZ').classes('flex-1')
            eingabe_ort = ui.input('Ort').classes('flex-1')

        eingabe_land = ui.input('Land', value='Deutschland').classes('w-full')

        def speichern():
            if not eingabe_nr.value.strip():
                ui.notify('Bitte eine Lieferantennummer eingeben.', type='warning')
                return
            if not eingabe_name.value.strip():
                ui.notify('Bitte einen Namen eingeben.', type='warning')
                return
            neue_zeile = {
                'lieferanten_nr': eingabe_nr.value.strip(),
                'name':           eingabe_name.value.strip(),
                'adresse':        eingabe_adresse.value,
                'plz':            eingabe_plz.value,
                'ort':            eingabe_ort.value,
                'land':           eingabe_land.value,
            }
            zeilen.append(neue_zeile)
            db.anlege_lieferant(neue_zeile)
            tabelle.rows = zeilen
            tabelle.update()
            zaehler_label.set_text(str(len(zeilen)))
            dialog.close()
            ui.notify(f'Lieferant „{eingabe_name.value}" angelegt.', type='positive')

        with ui.row().classes('justify-end gap-2 mt-6 w-full'):
            ui.button('Abbrechen', on_click=dialog.close).props('flat')
            ui.button('Speichern', icon='save', on_click=speichern).props('color=primary')

    dialog.open()


# ---------------------------------------------------------------------------
# Dialog: Lieferant bearbeiten
# ---------------------------------------------------------------------------
def dialog_lieferant_bearbeiten(auswahl: dict, zeilen: list, tabelle):
    if not auswahl['zeile']:
        ui.notify('Bitte zuerst einen Lieferanten auswählen.', type='warning')
        return
    snapshot = auswahl['zeile']
    zeile = next((z for z in zeilen if z.get('lieferanten_nr') == snapshot.get('lieferanten_nr')), None)
    if not zeile:
        ui.notify('Lieferant nicht gefunden.', type='negative')
        return

    with ui.dialog() as dialog, ui.card().style('width: 600px; max-width: 95vw'):
        ui.label('Lieferant bearbeiten').classes('text-lg font-bold mb-4')

        eingabe_nr      = ui.input('Lieferantennummer', value=zeile.get('lieferanten_nr', '')).classes('w-full')
        eingabe_name    = ui.input('Name',              value=zeile.get('name', '')).classes('w-full')
        eingabe_adresse = ui.input('Adresse',           value=zeile.get('adresse', '')).classes('w-full')

        with ui.row().classes('w-full gap-2'):
            eingabe_plz = ui.input('PLZ', value=zeile.get('plz', '')).classes('flex-1')
            eingabe_ort = ui.input('Ort', value=zeile.get('ort', '')).classes('flex-1')

        eingabe_land = ui.input('Land', value=zeile.get('land', '')).classes('w-full')

        def speichern():
            zeile.update({
                'lieferanten_nr': eingabe_nr.value.strip(),
                'name':           eingabe_name.value.strip(),
                'adresse':        eingabe_adresse.value,
                'plz':            eingabe_plz.value,
                'ort':            eingabe_ort.value,
                'land':           eingabe_land.value,
            })
            db.aktualisiere_lieferant(zeile)
            tabelle.rows = zeilen
            tabelle.update()
            dialog.close()
            ui.notify('Lieferant aktualisiert.', type='positive')

        with ui.row().classes('justify-end gap-2 mt-6 w-full'):
            ui.button('Abbrechen', on_click=dialog.close).props('flat')
            ui.button('Speichern', icon='save', on_click=speichern).props('color=primary')

    dialog.open()


# ---------------------------------------------------------------------------
# Dialog: Lieferant löschen (mit Bestätigung)
# ---------------------------------------------------------------------------
def dialog_lieferant_loeschen(auswahl: dict, zeilen: list, tabelle, zaehler_label):
    if not auswahl['zeile']:
        ui.notify('Bitte zuerst einen Lieferanten auswählen.', type='warning')
        return
    snapshot = auswahl['zeile']
    original = next((z for z in zeilen if z.get('lieferanten_nr') == snapshot.get('lieferanten_nr')), None)
    if not original:
        ui.notify('Lieferant nicht gefunden.', type='negative')
        return

    with ui.dialog() as dialog, ui.card().classes('w-80'):
        ui.label('Lieferant löschen').classes('text-lg font-bold mb-2')
        ui.label(
            f'Soll der Lieferant „{original.get("name", "?")}" wirklich gelöscht werden?'
        ).classes('text-slate-600 mb-4')

        def bestaetigen():
            db.loesche_lieferant(original.get('lieferanten_nr', ''))
            zeilen.remove(original)
            auswahl['zeile'] = None
            tabelle.rows = zeilen
            tabelle.update()
            zaehler_label.set_text(str(len(zeilen)))
            dialog.close()
            ui.notify('Lieferant gelöscht.', type='positive')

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
        'lieferanten_nr': hole('lieferanten_nr'),
        'name':           hole('name'),
        'adresse':        hole('adresse'),
        'plz':            hole('plz'),
        'ort':            hole('ort'),
        'land':           hole('land'),
    }


def _lese_csv(inhalt_bytes: bytes) -> list[dict]:
    text  = inhalt_bytes.decode('utf-8-sig')
    leser = csv.DictReader(io.StringIO(text), delimiter=';')
    fehlende = PFLICHTFELDER - set(leser.fieldnames or [])
    if fehlende:
        raise ValueError(f'Fehlende Pflichtfelder: {", ".join(sorted(fehlende))}')
    return [_zeile_aus_dict(z) for z in leser]


def _lese_xlsx(inhalt_bytes: bytes) -> list[dict]:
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
    {'name': 'lieferanten_nr', 'label': 'Lieferantennummer', 'field': 'lieferanten_nr', 'align': 'left'},
    {'name': 'name',           'label': 'Name',             'field': 'name',           'align': 'left'},
    {'name': 'plz',            'label': 'PLZ',              'field': 'plz',            'align': 'left'},
    {'name': 'ort',            'label': 'Ort',              'field': 'ort',            'align': 'left'},
    {'name': 'land',           'label': 'Land',             'field': 'land',           'align': 'left'},
]


# ---------------------------------------------------------------------------
# Dialog: Lieferanten importieren (CSV / XLSX)
# ---------------------------------------------------------------------------
def dialog_lieferanten_importieren(zeilen: list, tabelle, zaehler_label):
    vorschau_zeilen: list = []

    with ui.dialog() as dialog, ui.card().style('width: 820px; max-width: 96vw'):
        ui.label('Lieferanten importieren').classes('text-lg font-bold mb-2')

        # Hinweis-Box
        with ui.row().classes('items-start gap-3 mb-4').style(
            'background:#f0f9ff; border:1px solid #bae6fd; border-radius:12px; padding:14px'
        ):
            ui.icon('info').style('color:#0284c7; font-size:20px; margin-top:2px')
            with ui.column().classes('gap-1'):
                ui.label('Unterstützte Formate: CSV (Semikolon) und XLSX').classes('text-sm font-semibold text-slate-700')
                ui.label('Erste Zeile muss die Spaltennamen enthalten.').classes('text-sm text-slate-500')
                ui.label('Pflichtfelder: lieferanten_nr, name').classes('text-sm text-slate-500')
                ui.label(f'Kopfzeile: {CSV_VORLAGE_KOPFZEILE}').classes('text-xs text-slate-400').style('word-break:break-all')
                ui.button(
                    'CSV-Vorlage herunterladen', icon='download',
                    on_click=lambda: speichere_csv_vorlage(CSV_VORLAGE_KOPFZEILE, 'vorlage_lieferanten.csv')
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
                        row_key='lieferanten_nr',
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
            vorhandene_nummern = {z.get('lieferanten_nr') for z in zeilen}
            neu = uebersprungen = 0
            for vz in vorschau_zeilen:
                if vz['lieferanten_nr'] in vorhandene_nummern:
                    uebersprungen += 1
                else:
                    zeilen.append(vz)
                    db.anlege_lieferant(vz)
                    vorhandene_nummern.add(vz['lieferanten_nr'])
                    neu += 1
            tabelle.rows = zeilen
            tabelle.update()
            zaehler_label.set_text(str(len(zeilen)))
            dialog.close()
            meldung = f'{neu} Lieferant(en) importiert.'
            if uebersprungen:
                meldung += f' {uebersprungen} übersprungen (doppelte Lieferantennummer).'
            ui.notify(meldung, type='positive')

        with ui.row().classes('justify-end gap-2 mt-4 w-full'):
            ui.button('Abbrechen', on_click=dialog.close).props('flat')
            ui.button('Importieren', icon='upload', on_click=importieren_bestaetigen).props('color=teal')

    dialog.open()


# ---------------------------------------------------------------------------
# Hauptinhalt der Lieferanten-Seite
# ---------------------------------------------------------------------------
def erstelle_lieferanten_seite():
    zeilen  = db.lade_lieferanten()
    auswahl = {'zeile': None}

    ui.label('Lieferanten').classes('seiten-titel')
    ui.label('Lieferantenstammdaten verwalten, anlegen und bearbeiten.').classes('seiten-untertitel')

    with ui.column().classes('karte w-full'):

        # Statistik-Boxen
        with ui.row().classes('statistik-raster w-full'):
            with ui.column().classes('statistik-box'):
                ui.label('Lieferanten gesamt').classes('statistik-beschriftung')
                zaehler_gesamt = ui.label(str(len(zeilen))).classes('statistik-wert')

            with ui.column().classes('statistik-box'):
                ui.label('Ausgewählt').classes('statistik-beschriftung')
                zaehler_auswahl = ui.label('–').classes('statistik-wert')

        # Werkzeugleiste
        with ui.row().classes('werkzeugleiste'):
            ui.button(
                'Anlegen', icon='add',
                on_click=lambda: dialog_lieferant_anlegen(zeilen, tabelle, zaehler_gesamt)
            ).props('color=primary')

            ui.button(
                'Bearbeiten', icon='edit',
                on_click=lambda: dialog_lieferant_bearbeiten(auswahl, zeilen, tabelle)
            ).props('outline')

            ui.button(
                'Löschen', icon='delete',
                on_click=lambda: dialog_lieferant_loeschen(auswahl, zeilen, tabelle, zaehler_gesamt)
            ).props('color=negative outline')

            ui.button(
                'Importieren', icon='upload',
                on_click=lambda: dialog_lieferanten_importieren(zeilen, tabelle, zaehler_gesamt)
            ).props('color=teal')

        # Tabelle
        tabelle = ui.table(
            columns=LIEFERANTEN_SPALTEN,
            rows=zeilen,
            row_key='lieferanten_nr',
            selection='single',
            pagination=15,
        ).classes('w-full').props('flat')

        # Leerer Zustand
        with tabelle.add_slot('no-data'):
            with ui.column().classes('items-center q-pa-xl gap-2'):
                ui.icon('local_shipping').style('font-size:48px; color:#94a3b8')
                ui.label('Noch keine Lieferanten vorhanden').classes('text-slate-500 font-semibold')
                ui.label('Lege einen neuen Lieferanten über „Anlegen" an.').classes('text-slate-400 text-sm')

        # Auswahl-Ereignis
        def bei_auswahl(ereignis):
            ausgewaehlte = ereignis.args.get('rows', [])
            auswahl['zeile'] = ausgewaehlte[0] if ausgewaehlte else None
            zaehler_auswahl.set_text(
                auswahl['zeile'].get('lieferanten_nr', '–') if auswahl['zeile'] else '–'
            )

        tabelle.on('selection', bei_auswahl)

import csv
import io

import datenbank as db
from csv_export import speichere_csv_vorlage
import openpyxl
from nicegui import ui

# ---------------------------------------------------------------------------
# Spaltendefinition der Personaltabelle
# ---------------------------------------------------------------------------
PERSONAL_SPALTEN = [
    {'name': 'personal_nr',    'label': 'Personalnummer',  'field': 'personal_nr',    'align': 'left', 'sortable': True},
    {'name': 'name',           'label': 'Name',            'field': 'name',           'align': 'left', 'sortable': True},
    {'name': 'funktionsprofil','label': 'Funktionsprofil', 'field': 'funktionsprofil','align': 'left', 'sortable': True},
]

CSV_VORLAGE_KOPFZEILE = 'personal_nr;name;funktionsprofil'
PFLICHTFELDER = {'personal_nr', 'name'}


# ---------------------------------------------------------------------------
# Dialog: Personal anlegen
# ---------------------------------------------------------------------------
def dialog_personal_anlegen(zeilen: list, tabelle, zaehler_label):
    with ui.dialog() as dialog, ui.card().style('width: 500px; max-width: 95vw'):
        ui.label('Neues Personal anlegen').classes('text-lg font-bold mb-4')

        eingabe_personal_nr     = ui.input('Personalnummer').classes('w-full')
        eingabe_name            = ui.input('Name').classes('w-full')
        profil_namen            = db.hole_funktionsprofil_namen()
        eingabe_funktionsprofil = ui.select(
            profil_namen, label='Funktionsprofil'
        ).classes('w-full')
        if not profil_namen:
            ui.label('Noch keine Funktionsprofile vorhanden – bitte zuerst unter Einstellungen → Funktionsprofil anlegen.').classes('text-xs text-amber-600')

        def speichern():
            if not str(eingabe_personal_nr.value or '').strip():
                ui.notify('Bitte eine Personalnummer eingeben.', type='warning')
                return
            if not str(eingabe_name.value or '').strip():
                ui.notify('Bitte einen Namen eingeben.', type='warning')
                return
            neue_zeile = {
                'personal_nr':     str(eingabe_personal_nr.value or '').strip(),
                'name':            str(eingabe_name.value or '').strip(),
                'funktionsprofil': str(eingabe_funktionsprofil.value or '').strip(),
            }
            zeilen.append(neue_zeile)
            db.anlege_personal(neue_zeile)
            tabelle.rows = zeilen
            tabelle.update()
            zaehler_label.set_text(str(len(zeilen)))
            dialog.close()
            ui.notify(f'Personal „{eingabe_name.value}" angelegt.', type='positive')

        with ui.row().classes('justify-end gap-2 mt-6 w-full'):
            ui.button('Abbrechen', on_click=dialog.close).props('flat')
            ui.button('Speichern', icon='save', on_click=speichern).props('color=primary')

    dialog.open()


# ---------------------------------------------------------------------------
# Dialog: Personal bearbeiten
# ---------------------------------------------------------------------------
def dialog_personal_bearbeiten(auswahl: dict, zeilen: list, tabelle):
    if not auswahl['zeile']:
        ui.notify('Bitte zuerst eine Person auswählen.', type='warning')
        return
    snapshot = auswahl['zeile']
    zeile = next((z for z in zeilen if z.get('personal_nr') == snapshot.get('personal_nr')), None)
    if not zeile:
        ui.notify('Person nicht gefunden.', type='negative')
        return

    with ui.dialog() as dialog, ui.card().style('width: 500px; max-width: 95vw'):
        ui.label('Personal bearbeiten').classes('text-lg font-bold mb-4')

        eingabe_personal_nr     = ui.input('Personalnummer', value=zeile.get('personal_nr', '')).classes('w-full')
        eingabe_name            = ui.input('Name',           value=zeile.get('name', '')).classes('w-full')
        profil_namen            = db.hole_funktionsprofil_namen()
        aktuelles_profil        = zeile.get('funktionsprofil', '')
        if aktuelles_profil and aktuelles_profil not in profil_namen:
            profil_namen.append(aktuelles_profil)
        eingabe_funktionsprofil = ui.select(
            profil_namen, label='Funktionsprofil', value=aktuelles_profil or None
        ).classes('w-full')
        if not profil_namen:
            ui.label('Noch keine Funktionsprofile vorhanden – bitte zuerst unter Einstellungen → Funktionsprofil anlegen.').classes('text-xs text-amber-600')

        def speichern():
            if not str(eingabe_personal_nr.value or '').strip():
                ui.notify('Bitte eine Personalnummer eingeben.', type='warning')
                return
            if not str(eingabe_name.value or '').strip():
                ui.notify('Bitte einen Namen eingeben.', type='warning')
                return
            zeile.update({
                'personal_nr':     str(eingabe_personal_nr.value or '').strip(),
                'name':            str(eingabe_name.value or '').strip(),
                'funktionsprofil': str(eingabe_funktionsprofil.value or '').strip(),
            })
            db.aktualisiere_personal(zeile)
            tabelle.rows = zeilen
            tabelle.update()
            dialog.close()
            ui.notify('Personal aktualisiert.', type='positive')

        with ui.row().classes('justify-end gap-2 mt-6 w-full'):
            ui.button('Abbrechen', on_click=dialog.close).props('flat')
            ui.button('Speichern', icon='save', on_click=speichern).props('color=primary')

    dialog.open()


# ---------------------------------------------------------------------------
# Dialog: Personal löschen (mit Bestätigung)
# ---------------------------------------------------------------------------
def dialog_personal_loeschen(auswahl: dict, zeilen: list, tabelle, zaehler_label):
    if not auswahl['zeile']:
        ui.notify('Bitte zuerst eine Person auswählen.', type='warning')
        return
    snapshot = auswahl['zeile']
    original = next((z for z in zeilen if z.get('personal_nr') == snapshot.get('personal_nr')), None)
    if not original:
        ui.notify('Person nicht gefunden.', type='negative')
        return

    with ui.dialog() as dialog, ui.card().classes('w-80'):
        ui.label('Personal löschen').classes('text-lg font-bold mb-2')
        ui.label(
            f'Soll „{original.get("name", "?")} ({original.get("personal_nr", "?")})" wirklich gelöscht werden?'
        ).classes('text-slate-600 mb-4')

        def bestaetigen():
            db.loesche_personal(original.get('personal_nr', ''))
            zeilen.remove(original)
            auswahl['zeile'] = None
            tabelle.rows = zeilen
            tabelle.update()
            zaehler_label.set_text(str(len(zeilen)))
            dialog.close()
            ui.notify('Person gelöscht.', type='positive')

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
        'personal_nr':     hole('personal_nr'),
        'name':            hole('name'),
        'funktionsprofil': hole('funktionsprofil'),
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
    {'name': 'personal_nr',    'label': 'Personalnummer',  'field': 'personal_nr',    'align': 'left'},
    {'name': 'name',           'label': 'Name',            'field': 'name',           'align': 'left'},
    {'name': 'funktionsprofil','label': 'Funktionsprofil', 'field': 'funktionsprofil','align': 'left'},
]


# ---------------------------------------------------------------------------
# Dialog: Personal importieren (CSV / XLSX)
# ---------------------------------------------------------------------------
def dialog_personal_importieren(zeilen: list, tabelle, zaehler_label):
    vorschau_zeilen: list = []

    with ui.dialog() as dialog, ui.card().style('width: 820px; max-width: 96vw'):
        ui.label('Personal importieren').classes('text-lg font-bold mb-2')

        with ui.row().classes('items-start gap-3 mb-4').style(
            'background:#f0f9ff; border:1px solid #bae6fd; border-radius:12px; padding:14px'
        ):
            ui.icon('info').style('color:#0284c7; font-size:20px; margin-top:2px')
            with ui.column().classes('gap-1'):
                ui.label('Unterstützte Formate: CSV (Semikolon) und XLSX').classes('text-sm font-semibold text-slate-700')
                ui.label('Erste Zeile muss die Spaltennamen enthalten.').classes('text-sm text-slate-500')
                ui.label('Pflichtfelder: personal_nr, name').classes('text-sm text-slate-500')
                ui.label(f'Kopfzeile: {CSV_VORLAGE_KOPFZEILE}').classes('text-xs text-slate-400').style('word-break:break-all')
                ui.button(
                    'CSV-Vorlage herunterladen', icon='download',
                    on_click=lambda: speichere_csv_vorlage(CSV_VORLAGE_KOPFZEILE, 'vorlage_personal.csv')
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
                        row_key='personal_nr',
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
            vorhandene_nummern = {z.get('personal_nr') for z in zeilen}
            neu = uebersprungen = 0
            for vz in vorschau_zeilen:
                if vz['personal_nr'] in vorhandene_nummern:
                    uebersprungen += 1
                else:
                    zeilen.append(vz)
                    db.anlege_personal(vz)
                    vorhandene_nummern.add(vz['personal_nr'])
                    neu += 1
            tabelle.rows = zeilen
            tabelle.update()
            zaehler_label.set_text(str(len(zeilen)))
            dialog.close()
            meldung = f'{neu} Person(en) importiert.'
            if uebersprungen:
                meldung += f' {uebersprungen} übersprungen (doppelte Personalnummer).'
            ui.notify(meldung, type='positive')

        with ui.row().classes('justify-end gap-2 mt-4 w-full'):
            ui.button('Abbrechen', on_click=dialog.close).props('flat')
            ui.button('Importieren', icon='upload', on_click=importieren_bestaetigen).props('color=teal')

    dialog.open()


# ---------------------------------------------------------------------------
# Hauptinhalt der Personal-Seite
# ---------------------------------------------------------------------------
def erstelle_personal_seite():
    zeilen  = db.lade_personal()
    auswahl = {'zeile': None}

    ui.label('Personal').classes('seiten-titel')
    ui.label('Personalstammdaten verwalten, anlegen und bearbeiten.').classes('seiten-untertitel')

    with ui.column().classes('karte w-full'):

        # Statistik-Boxen
        with ui.row().classes('statistik-raster w-full'):
            with ui.column().classes('statistik-box'):
                ui.label('Personal gesamt').classes('statistik-beschriftung')
                zaehler_gesamt = ui.label(str(len(zeilen))).classes('statistik-wert')

            with ui.column().classes('statistik-box'):
                ui.label('Ausgewählt').classes('statistik-beschriftung')
                zaehler_auswahl = ui.label('–').classes('statistik-wert')

        # Werkzeugleiste
        with ui.row().classes('werkzeugleiste'):
            ui.button(
                'Anlegen', icon='add',
                on_click=lambda: dialog_personal_anlegen(zeilen, tabelle, zaehler_gesamt)
            ).props('color=primary')

            ui.button(
                'Bearbeiten', icon='edit',
                on_click=lambda: dialog_personal_bearbeiten(auswahl, zeilen, tabelle)
            ).props('outline')

            ui.button(
                'Löschen', icon='delete',
                on_click=lambda: dialog_personal_loeschen(auswahl, zeilen, tabelle, zaehler_gesamt)
            ).props('color=negative outline')

            ui.button(
                'Importieren', icon='upload',
                on_click=lambda: dialog_personal_importieren(zeilen, tabelle, zaehler_gesamt)
            ).props('color=teal')

        # Tabelle
        tabelle = ui.table(
            columns=PERSONAL_SPALTEN,
            rows=zeilen,
            row_key='personal_nr',
            selection='single',
            pagination=15,
        ).classes('w-full').props('flat')

        # Leerer Zustand
        with tabelle.add_slot('no-data'):
            with ui.column().classes('items-center q-pa-xl gap-2'):
                ui.icon('badge').style('font-size:48px; color:#94a3b8')
                ui.label('Noch kein Personal vorhanden').classes('text-slate-500 font-semibold')
                ui.label('Lege eine neue Person über „Anlegen" an.').classes('text-slate-400 text-sm')

        # Auswahl-Ereignis
        def bei_auswahl(ereignis):
            ausgewaehlte = ereignis.args.get('rows', [])
            auswahl['zeile'] = ausgewaehlte[0] if ausgewaehlte else None
            zaehler_auswahl.set_text(
                auswahl['zeile'].get('personal_nr', '–') if auswahl['zeile'] else '–'
            )

        tabelle.on('selection', bei_auswahl)

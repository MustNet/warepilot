import csv
import io

import datenbank as db
from csv_export import speichere_csv_vorlage
import openpyxl
from nicegui import ui

# ---------------------------------------------------------------------------
# Spaltendefinition der Lagerplatztabelle
# ---------------------------------------------------------------------------
LAGERPLATZ_SPALTEN = [
    {'name': 'platz',           'label': 'Platz',           'field': 'platz',           'align': 'left', 'sortable': True},
    {'name': 'platztyp',        'label': 'Platztyp',        'field': 'platztyp',        'align': 'left', 'sortable': True},
    {'name': 'platzbezeichnung','label': 'Platzbezeichnung','field': 'platzbezeichnung','align': 'left'},
    {'name': 'bereich',         'label': 'Bereich',         'field': 'bereich',         'align': 'left', 'sortable': True},
    {'name': 'belegt',          'label': 'Belegt',          'field': 'belegt',          'align': 'left'},
    {'name': 'transport_knz',   'label': 'Transport-Knz',   'field': 'transport_knz',   'align': 'left'},
]

PLATZTYPEN      = ['K', 'R', 'WE', 'WA', 'SP']
PLATZBEZEICHNUNG = {
    'K':  'Kommissionierplatz',
    'R':  'Reserveplatz',
    'WE': 'Wareneingangsplatz',
    'WA': 'Warenausgangsplatz',
    'SP': 'Sperrplatz',
}
BELEGT_OPTIONEN       = ['Nein', 'Ja']
TRANSPORT_KNZ_OPTIONEN = ['N', 'J']

CSV_VORLAGE_KOPFZEILE = 'platz;platztyp;platzbezeichnung;bereich;belegt;transport_knz'
PFLICHTFELDER = {'platz', 'platztyp'}


# ---------------------------------------------------------------------------
# Hilfsfunktion: Platzformat zusammensetzen und aufteilen
# ---------------------------------------------------------------------------
def _platz_zusammensetzen(bereich: str, regal: str, fach: str, ebene: str) -> str:
    return f'{bereich}-{regal}-{fach}-{ebene}'

def _platz_aufteilen(platz: str) -> tuple[str, str, str, str]:
    teile = platz.split('-')
    while len(teile) < 4:
        teile.append('')
    return teile[0], teile[1], teile[2], teile[3]


# ---------------------------------------------------------------------------
# Dialog: Lagerplatz anlegen
# ---------------------------------------------------------------------------
def dialog_lagerplatz_anlegen(zeilen: list, tabelle, zaehler_label):
    with ui.dialog() as dialog, ui.card().style('width: 600px; max-width: 95vw'):
        ui.label('Neuen Lagerplatz anlegen').classes('text-lg font-bold mb-4')

        # Platzformat: Bereich-Regal-Fach-Ebene (z. B. 10-10-100-01)
        ui.label('Platz (Bereich – Regal – Fach – Ebene)').classes('text-sm text-slate-500 -mb-2')
        with ui.row().classes('w-full gap-2'):
            eingabe_bereich_nr = ui.input('Bereich').classes('flex-1').props('placeholder="10"')
            eingabe_regal      = ui.input('Regal').classes('flex-1').props('placeholder="10"')
            eingabe_fach       = ui.input('Fach').classes('flex-1').props('placeholder="100"')
            eingabe_ebene      = ui.input('Ebene').classes('flex-1').props('placeholder="01"')

        def bei_platztyp_wahl(wert):
            eingabe_platzbezeichnung.set_value(PLATZBEZEICHNUNG.get(wert, ''))

        eingabe_platztyp = ui.select(
            PLATZTYPEN, label='Platztyp',
            on_change=lambda e: bei_platztyp_wahl(e.value)
        ).classes('w-full')

        eingabe_platzbezeichnung = ui.input('Platzbezeichnung').classes('w-full')

        with ui.row().classes('w-full gap-2'):
            eingabe_belegt        = ui.select(BELEGT_OPTIONEN,        label='Belegt',        value='Nein').classes('flex-1')
            eingabe_transport_knz = ui.select(TRANSPORT_KNZ_OPTIONEN, label='Transport-Knz', value='N').classes('flex-1')

        def speichern():
            b = str(eingabe_bereich_nr.value or '').strip()
            r = str(eingabe_regal.value or '').strip()
            f = str(eingabe_fach.value or '').strip()
            e = str(eingabe_ebene.value or '').strip()
            if not b or not r or not f or not e:
                ui.notify('Bitte alle vier Platzfelder ausfüllen (Bereich, Regal, Fach, Ebene).', type='warning')
                return
            if not eingabe_platztyp.value:
                ui.notify('Bitte einen Platztyp auswählen.', type='warning')
                return
            platz = _platz_zusammensetzen(b, r, f, e)
            neue_zeile = {
                'platz':            platz,
                'platztyp':         eingabe_platztyp.value,
                'platzbezeichnung': eingabe_platzbezeichnung.value,
                'bereich':          b,
                'belegt':           eingabe_belegt.value or 'Nein',
                'transport_knz':    eingabe_transport_knz.value,
            }
            zeilen.append(neue_zeile)
            db.anlege_lagerplatz(neue_zeile)
            tabelle.rows = zeilen
            tabelle.update()
            zaehler_label.set_text(str(len(zeilen)))
            dialog.close()
            ui.notify(f'Lagerplatz „{platz}" angelegt.', type='positive')

        with ui.row().classes('justify-end gap-2 mt-6 w-full'):
            ui.button('Abbrechen', on_click=dialog.close).props('flat')
            ui.button('Speichern', icon='save', on_click=speichern).props('color=primary')

    dialog.open()


# ---------------------------------------------------------------------------
# Dialog: Lagerplatz bearbeiten
# ---------------------------------------------------------------------------
def dialog_lagerplatz_bearbeiten(auswahl: dict, zeilen: list, tabelle):
    if not auswahl['zeile']:
        ui.notify('Bitte zuerst einen Lagerplatz auswählen.', type='warning')
        return
    snapshot = auswahl['zeile']
    zeile = next((z for z in zeilen if z.get('platz') == snapshot.get('platz')), None)
    if not zeile:
        ui.notify('Lagerplatz nicht gefunden.', type='negative')
        return

    b0, r0, f0, e0 = _platz_aufteilen(zeile.get('platz', ''))

    with ui.dialog() as dialog, ui.card().style('width: 600px; max-width: 95vw'):
        ui.label('Lagerplatz bearbeiten').classes('text-lg font-bold mb-4')

        ui.label('Platz (Bereich – Regal – Fach – Ebene)').classes('text-sm text-slate-500 -mb-2')
        with ui.row().classes('w-full gap-2'):
            eingabe_bereich_nr = ui.input('Bereich', value=b0).classes('flex-1')
            eingabe_regal      = ui.input('Regal',   value=r0).classes('flex-1')
            eingabe_fach       = ui.input('Fach',    value=f0).classes('flex-1')
            eingabe_ebene      = ui.input('Ebene',   value=e0).classes('flex-1')

        def bei_platztyp_wahl_bearb(wert):
            eingabe_platzbezeichnung.set_value(PLATZBEZEICHNUNG.get(wert, ''))

        eingabe_platztyp = ui.select(
            PLATZTYPEN, label='Platztyp', value=zeile.get('platztyp', ''),
            on_change=lambda e: bei_platztyp_wahl_bearb(e.value)
        ).classes('w-full')

        eingabe_platzbezeichnung = ui.input('Platzbezeichnung', value=zeile.get('platzbezeichnung', '')).classes(
            'w-full')

        with ui.row().classes('w-full gap-2'):
            eingabe_belegt        = ui.select(BELEGT_OPTIONEN,        label='Belegt',        value=zeile.get('belegt', 'Nein')).classes('flex-1')
            eingabe_transport_knz = ui.select(TRANSPORT_KNZ_OPTIONEN, label='Transport-Knz', value=zeile.get('transport_knz', 'N')).classes('flex-1')

        def speichern():
            b = str(eingabe_bereich_nr.value or '').strip()
            r = str(eingabe_regal.value or '').strip()
            f = str(eingabe_fach.value or '').strip()
            e = str(eingabe_ebene.value or '').strip()
            if not b or not r or not f or not e:
                ui.notify('Bitte alle vier Platzfelder ausfüllen.', type='warning')
                return
            zeile.update({
                'platz':            _platz_zusammensetzen(b, r, f, e),
                'platztyp':         eingabe_platztyp.value,
                'platzbezeichnung': eingabe_platzbezeichnung.value,
                'bereich':          b,
                'belegt':           eingabe_belegt.value or 'Nein',
                'transport_knz':    eingabe_transport_knz.value,
            })
            db.aktualisiere_lagerplatz(zeile)
            tabelle.rows = zeilen
            tabelle.update()
            dialog.close()
            ui.notify('Lagerplatz aktualisiert.', type='positive')

        with ui.row().classes('justify-end gap-2 mt-6 w-full'):
            ui.button('Abbrechen', on_click=dialog.close).props('flat')
            ui.button('Speichern', icon='save', on_click=speichern).props('color=primary')

    dialog.open()


# ---------------------------------------------------------------------------
# Dialog: Lagerplatz löschen (mit Bestätigung)
# ---------------------------------------------------------------------------
def dialog_lagerplatz_loeschen(auswahl: dict, zeilen: list, tabelle, zaehler_label):
    if not auswahl['zeile']:
        ui.notify('Bitte zuerst einen Lagerplatz auswählen.', type='warning')
        return
    snapshot = auswahl['zeile']
    original = next((z for z in zeilen if z.get('platz') == snapshot.get('platz')), None)
    if not original:
        ui.notify('Lagerplatz nicht gefunden.', type='negative')
        return

    with ui.dialog() as dialog, ui.card().classes('w-80'):
        ui.label('Lagerplatz löschen').classes('text-lg font-bold mb-2')
        ui.label(
            f'Soll der Lagerplatz „{original.get("platz", "?")}" wirklich gelöscht werden?'
        ).classes('text-slate-600 mb-4')

        def bestaetigen():
            db.loesche_lagerplatz(original.get('platz', ''))
            zeilen.remove(original)
            auswahl['zeile'] = None
            tabelle.rows = zeilen
            tabelle.update()
            zaehler_label.set_text(str(len(zeilen)))
            dialog.close()
            ui.notify('Lagerplatz gelöscht.', type='positive')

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

    platz     = hole('platz')
    platztyp  = hole('platztyp')

    # Bereich aus erstem Segment des Platzes ableiten, falls nicht angegeben
    bereich = hole('bereich') or (platz.split('-')[0] if platz else '')

    # Platzbezeichnung automatisch setzen, falls nicht angegeben
    platzbezeichnung = hole('platzbezeichnung') or PLATZBEZEICHNUNG.get(platztyp, '')

    return {
        'platz':            platz,
        'platztyp':         platztyp,
        'platzbezeichnung': platzbezeichnung,
        'bereich':          bereich,
        'belegt':           hole('belegt', 'Nein'),
        'transport_knz':    hole('transport_knz', 'N'),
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
    {'name': 'platz',    'label': 'Platz',    'field': 'platz',    'align': 'left'},
    {'name': 'platztyp', 'label': 'Platztyp', 'field': 'platztyp', 'align': 'left'},
    {'name': 'bereich',  'label': 'Bereich',  'field': 'bereich',  'align': 'left'},
    {'name': 'belegt',   'label': 'Belegt',   'field': 'belegt',   'align': 'left'},
]


# ---------------------------------------------------------------------------
# Dialog: Lagerplätze importieren (CSV / XLSX)
# ---------------------------------------------------------------------------
def dialog_lagerplatz_importieren(zeilen: list, tabelle, zaehler_label):
    vorschau_zeilen: list = []

    with ui.dialog() as dialog, ui.card().style('width: 820px; max-width: 96vw'):
        ui.label('Lagerplätze importieren').classes('text-lg font-bold mb-2')

        with ui.row().classes('items-start gap-3 mb-4').style(
            'background:#f0f9ff; border:1px solid #bae6fd; border-radius:12px; padding:14px'
        ):
            ui.icon('info').style('color:#0284c7; font-size:20px; margin-top:2px')
            with ui.column().classes('gap-1'):
                ui.label('Unterstützte Formate: CSV (Semikolon) und XLSX').classes('text-sm font-semibold text-slate-700')
                ui.label('Erste Zeile muss die Spaltennamen enthalten.').classes('text-sm text-slate-500')
                ui.label('Pflichtfelder: platz, platztyp').classes('text-sm text-slate-500')
                ui.label(f'Kopfzeile: {CSV_VORLAGE_KOPFZEILE}').classes('text-xs text-slate-400').style('word-break:break-all')
                ui.button(
                    'CSV-Vorlage herunterladen', icon='download',
                    on_click=lambda: speichere_csv_vorlage(CSV_VORLAGE_KOPFZEILE, 'vorlage_lagerplatz.csv')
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
            vorhandene_plaetze = {z.get('platz') for z in zeilen}
            neu = uebersprungen = 0
            for vz in vorschau_zeilen:
                if vz['platz'] in vorhandene_plaetze:
                    uebersprungen += 1
                else:
                    zeilen.append(vz)
                    db.anlege_lagerplatz(vz)
                    vorhandene_plaetze.add(vz['platz'])
                    neu += 1
            tabelle.rows = zeilen
            tabelle.update()
            zaehler_label.set_text(str(len(zeilen)))
            dialog.close()
            meldung = f'{neu} Lagerplatz/Lagerplätze importiert.'
            if uebersprungen:
                meldung += f' {uebersprungen} übersprungen (doppelter Platz).'
            ui.notify(meldung, type='positive')

        with ui.row().classes('justify-end gap-2 mt-4 w-full'):
            ui.button('Abbrechen', on_click=dialog.close).props('flat')
            ui.button('Importieren', icon='upload', on_click=importieren_bestaetigen).props('color=teal')

    dialog.open()


# ---------------------------------------------------------------------------
# Hauptinhalt der Lagerplatz-Seite
# ---------------------------------------------------------------------------
def erstelle_lagerplatz_seite():
    zeilen  = db.lade_lagerplaetze()
    auswahl = {'zeile': None}

    ui.label('Lagerplatz').classes('seiten-titel')
    ui.label('Lagerplätze verwalten, anlegen und bearbeiten.').classes('seiten-untertitel')

    with ui.column().classes('karte w-full'):

        # Statistik-Boxen
        with ui.row().classes('statistik-raster w-full'):
            with ui.column().classes('statistik-box'):
                ui.label('Lagerplätze gesamt').classes('statistik-beschriftung')
                zaehler_gesamt = ui.label(str(len(zeilen))).classes('statistik-wert')

            with ui.column().classes('statistik-box'):
                ui.label('Ausgewählt').classes('statistik-beschriftung')
                zaehler_auswahl = ui.label('–').classes('statistik-wert')

        # Werkzeugleiste
        with ui.row().classes('werkzeugleiste'):
            ui.button(
                'Anlegen', icon='add',
                on_click=lambda: dialog_lagerplatz_anlegen(zeilen, tabelle, zaehler_gesamt)
            ).props('color=primary')

            ui.button(
                'Bearbeiten', icon='edit',
                on_click=lambda: dialog_lagerplatz_bearbeiten(auswahl, zeilen, tabelle)
            ).props('outline')

            ui.button(
                'Löschen', icon='delete',
                on_click=lambda: dialog_lagerplatz_loeschen(auswahl, zeilen, tabelle, zaehler_gesamt)
            ).props('color=negative outline')

            ui.button(
                'Importieren', icon='upload',
                on_click=lambda: dialog_lagerplatz_importieren(zeilen, tabelle, zaehler_gesamt)
            ).props('color=teal')

        # Tabelle
        tabelle = ui.table(
            columns=LAGERPLATZ_SPALTEN,
            rows=zeilen,
            row_key='platz',
            selection='single',
            pagination=15,
        ).classes('w-full').props('flat')

        # Leerer Zustand
        with tabelle.add_slot('no-data'):
            with ui.column().classes('items-center q-pa-xl gap-2'):
                ui.icon('warehouse').style('font-size:48px; color:#94a3b8')
                ui.label('Noch keine Lagerplätze vorhanden').classes('text-slate-500 font-semibold')
                ui.label('Lege einen neuen Lagerplatz über „Anlegen" an.').classes('text-slate-400 text-sm')

        # Auswahl-Ereignis
        def bei_auswahl(ereignis):
            ausgewaehlte = ereignis.args.get('rows', [])
            auswahl['zeile'] = ausgewaehlte[0] if ausgewaehlte else None
            zaehler_auswahl.set_text(
                auswahl['zeile'].get('platz', '–') if auswahl['zeile'] else '–'
            )

        tabelle.on('selection', bei_auswahl)

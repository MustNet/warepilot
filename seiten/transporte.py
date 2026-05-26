import csv
import io

import datenbank as db
from csv_export import speichere_csv_vorlage
import openpyxl
from nicegui import ui

# ---------------------------------------------------------------------------
# Spaltendefinition der Transporttabelle
# ---------------------------------------------------------------------------
TRANSPORT_SPALTEN = [
    {'name': 'transport_nr',      'label': 'Transportnummer',    'field': 'transport_nr',      'align': 'left', 'sortable': True},
    {'name': 'transporttyp',      'label': 'Transporttyp',       'field': 'transporttyp',      'align': 'left', 'sortable': True},
    {'name': 'artikel_nr',        'label': 'Artikel Nr.',        'field': 'artikel_nr',        'align': 'left', 'sortable': True},
    {'name': 'artikelbezeichnung','label': 'Artikelbezeichnung', 'field': 'artikelbezeichnung','align': 'left'},
    {'name': 'zustand',           'label': 'Zustand',            'field': 'zustand',           'align': 'left', 'sortable': True},
    {'name': 'ist_menge',         'label': 'Ist-Menge',          'field': 'ist_menge',         'align': 'right', 'sortable': True},
    {'name': 'quellplatz',        'label': 'Quellplatz',         'field': 'quellplatz',        'align': 'left'},
    {'name': 'zielplatz',         'label': 'Zielplatz',          'field': 'zielplatz',         'align': 'left'},
]

ZUSTAND_OPTIONEN    = ['0 – verfügbar', '1 – Strategiert', '2 – Gesperrt']
TRANSPORTTYP_OPTIONEN = ['Nachschub', 'Umlagerung']

CSV_VORLAGE_KOPFZEILE = 'transport_nr;transporttyp;artikel_nr;artikelbezeichnung;zustand;ist_menge;quellplatz;zielplatz'
PFLICHTFELDER = {'artikel_nr'}


# ---------------------------------------------------------------------------
# Hilfsfunktion: Quellplatz-Optionen aus Bestand ermitteln
# ---------------------------------------------------------------------------
def _quellplatz_optionen(artikel_nr: str) -> tuple[list[str], dict]:
    """Gibt (Anzeigeliste, {Label: bestand_dict}) für den gewählten Artikel zurück.
    Nur Bestände mit transport_knz='N' (noch nicht reserviert).
    Doppelte Anzeigetexte werden mit (2), (3) … unterschieden."""
    bestand_liste = db.hole_bestand_fuer_artikel_transport(artikel_nr)
    optionen: list[str] = []
    mapping: dict[str, dict] = {}
    zaehler: dict[str, int] = {}
    for b in bestand_liste:
        basis = f'{b["platz"]}  ({b["menge"]} {b["iso_einheit"]})'
        n = zaehler.get(basis, 0) + 1
        zaehler[basis] = n
        label = basis if n == 1 else f'{basis} ({n})'
        optionen.append(label)
        mapping[label] = b
    return optionen, mapping


# ---------------------------------------------------------------------------
# Dialog: Transport anlegen
# ---------------------------------------------------------------------------
def dialog_transport_anlegen(zeilen: list, tabelle, zaehler_label):
    auto_nr      = db.naechste_transport_nr()
    freie_plaetze = [p.get('platz', '') for p in db.hole_freie_lagerplaetze()]

    # Interner Zustand: Quellplatz-Mapping (Label → bestand_dict)
    quell_map: dict[str, dict] = {}
    # refs ermöglicht späte Bindung: bei_artikel_wechsel wird vor den Widgets
    # definiert, greift aber erst beim Aufruf auf die dann bereits erzeugten Widgets zu.
    refs: dict = {}

    def bei_artikel_wechsel(e):
        artikel_nr = str(e.value or '').strip()
        artikel = db.finde_artikel_nach_nummer(artikel_nr)
        refs['bezeichnung'].set_value(
            str(artikel.get('bezeichnung', '') or '') if artikel else ''
        )
        quell_map.clear()
        opts, mapping = _quellplatz_optionen(artikel_nr)
        quell_map.update(mapping)
        refs['quellplatz'].options = opts
        refs['quellplatz'].value   = None
        refs['quellplatz'].update()
        if not opts:
            ui.notify(
                f'Kein Bestand für Artikel „{artikel_nr}" vorhanden '
                f'oder bereits vollständig für Transporte reserviert.',
                type='warning',
            )

    artikel_optionen = db.hole_artikel_optionen()

    with ui.dialog() as dialog, ui.card().style('width: 640px; max-width: 95vw'):
        ui.label('Neuen Transport anlegen').classes('text-lg font-bold mb-4')

        # 1. Transportnummer – nur Anzeige
        with ui.row().classes('w-full items-center gap-2 mb-2'):
            ui.label('Transportnummer:').classes('text-sm text-slate-500')
            ui.label(auto_nr).classes('text-sm font-bold text-slate-700')

        # 2. Artikel Nr.
        eingabe_artikel_nr = ui.select(
            artikel_optionen,
            label='Artikel Nr.',
            on_change=bei_artikel_wechsel,
        ).classes('w-full').props('use-input input-debounce=0')

        if not artikel_optionen:
            ui.label(
                'Noch keine Artikel vorhanden. Bitte zuerst Artikel anlegen.'
            ).classes('text-sm text-amber-600')

        # 3. Artikelbezeichnung (wird automatisch befüllt)
        refs['bezeichnung'] = eingabe_artikelbezeichnung = ui.input(
            'Artikelbezeichnung'
        ).classes('w-full').props('readonly')

        # 4. Transporttyp
        eingabe_transporttyp = ui.select(
            TRANSPORTTYP_OPTIONEN, label='Transporttyp', value='Nachschub'
        ).classes('w-full')

        # 5. Quellplatz (dynamisch je nach Artikel)
        refs['quellplatz'] = eingabe_quellplatz = ui.select(
            [], label='Quellplatz (Bestand des Artikels)',
        ).classes('w-full').props('use-input input-debounce=0')

        # 6. Zielplatz (freie Lagerplätze ohne Transport-KNZ)
        eingabe_zielplatz = ui.select(
            freie_plaetze,
            label='Zielplatz (freier Lagerplatz)',
        ).classes('w-full').props('use-input input-debounce=0')

        if not freie_plaetze:
            ui.label('Keine freien Lagerplätze vorhanden.').classes('text-sm text-amber-600')

        def speichern():
            artikel_nr = str(eingabe_artikel_nr.value or '').strip()
            if not artikel_nr:
                ui.notify('Bitte eine Artikel Nr. auswählen.', type='warning')
                return
            quell_label = eingabe_quellplatz.value
            if not quell_label:
                ui.notify('Bitte einen Quellplatz auswählen.', type='warning')
                return
            zielplatz = str(eingabe_zielplatz.value or '').strip()
            if not zielplatz:
                ui.notify('Bitte einen Zielplatz auswählen.', type='warning')
                return

            bestand = quell_map.get(quell_label)
            if not bestand:
                ui.notify('Bestandseintrag nicht mehr vorhanden. Bitte Dialog neu öffnen.', type='negative')
                return

            # Quellplatz-Bestand: Transport-KNZ setzen
            bestand['transport_knz'] = 'J'
            db.aktualisiere_bestand(bestand)

            # Zielplatz-Lagerplatz: Transport-KNZ setzen (damit er nicht nochmal als frei gilt)
            ziel_lp = db.finde_lagerplatz_nach_platz(zielplatz)
            if ziel_lp:
                ziel_lp['transport_knz'] = 'J'
                db.aktualisiere_lagerplatz(ziel_lp)

            neue_zeile = {
                'transport_nr':      auto_nr,
                'transporttyp':      eingabe_transporttyp.value or 'Nachschub',
                'artikel_nr':        artikel_nr,
                'artikelbezeichnung':eingabe_artikelbezeichnung.value,
                'zustand':           '1 – Strategiert',
                'ist_menge':         bestand.get('menge', '0'),
                'quellplatz':        bestand.get('platz', ''),
                'zielplatz':         zielplatz,
            }
            zeilen.append(neue_zeile)
            db.anlege_transport(neue_zeile)
            tabelle.rows = zeilen
            tabelle.update()
            zaehler_label.set_text(str(len(zeilen)))
            dialog.close()
            ui.notify(f'Transport „{auto_nr}" angelegt.', type='positive')

        with ui.row().classes('justify-end gap-2 mt-6 w-full'):
            ui.button('Abbrechen', on_click=dialog.close).props('flat')
            ui.button('Speichern', icon='save', on_click=speichern).props('color=primary')

    dialog.open()


# ---------------------------------------------------------------------------
# Dialog: Transport bearbeiten
# ---------------------------------------------------------------------------
def dialog_transport_bearbeiten(auswahl: dict, zeilen: list, tabelle):
    if not auswahl['zeile']:
        ui.notify('Bitte zuerst einen Transport auswählen.', type='warning')
        return
    snapshot = auswahl['zeile']
    zeile = next((z for z in zeilen if z.get('transport_nr') == snapshot.get('transport_nr')), None)
    if not zeile:
        ui.notify('Transport nicht gefunden.', type='negative')
        return

    # Freie Lagerplätze + aktuellen Zielplatz zusammenführen (damit bestehender Wert auswählbar bleibt)
    freie_plaetze = [p.get('platz', '') for p in db.hole_freie_lagerplaetze()]
    akt_zielplatz = zeile.get('zielplatz', '')
    if akt_zielplatz and akt_zielplatz not in freie_plaetze:
        freie_plaetze.insert(0, akt_zielplatz)

    with ui.dialog() as dialog, ui.card().style('width: 640px; max-width: 95vw'):
        ui.label('Transport bearbeiten').classes('text-lg font-bold mb-4')

        # 1. Transportnummer – nur Anzeige
        with ui.row().classes('w-full items-center gap-2 mb-2'):
            ui.label('Transportnummer:').classes('text-sm text-slate-500')
            ui.label(zeile.get('transport_nr', '')).classes('text-sm font-bold text-slate-700')

        # 2. Artikel Nr. – gesperrt nach Anlage
        ui.input('Artikel Nr.', value=zeile.get('artikel_nr', '')).classes('w-full').props('readonly')

        # 3. Artikelbezeichnung – gesperrt
        ui.input('Artikelbezeichnung', value=zeile.get('artikelbezeichnung', '')).classes('w-full').props('readonly')

        # 4. Transporttyp
        aktueller_typ = zeile.get('transporttyp', 'Nachschub')
        if aktueller_typ not in TRANSPORTTYP_OPTIONEN:
            aktueller_typ = 'Nachschub'
        eingabe_transporttyp = ui.select(
            TRANSPORTTYP_OPTIONEN, label='Transporttyp', value=aktueller_typ
        ).classes('w-full')

        # 5. Quellplatz – gesperrt nach Anlage
        ui.input('Quellplatz', value=zeile.get('quellplatz', '')).classes('w-full').props('readonly')

        # 6. Zielplatz – änderbar, nur freie + aktueller Platz
        eingabe_zielplatz = ui.select(
            freie_plaetze,
            label='Zielplatz (freier Lagerplatz)',
            value=akt_zielplatz or None,
        ).classes('w-full').props('use-input input-debounce=0')

        def speichern():
            zielplatz_neu = str(eingabe_zielplatz.value or '').strip()
            if not zielplatz_neu:
                ui.notify('Bitte einen Zielplatz auswählen.', type='warning')
                return

            # Zielplatz-KNZ tauschen wenn geändert
            if zielplatz_neu != akt_zielplatz:
                if akt_zielplatz:
                    alter_lp = db.finde_lagerplatz_nach_platz(akt_zielplatz)
                    if alter_lp:
                        alter_lp['transport_knz'] = 'N'
                        db.aktualisiere_lagerplatz(alter_lp)
                neuer_lp = db.finde_lagerplatz_nach_platz(zielplatz_neu)
                if neuer_lp:
                    neuer_lp['transport_knz'] = 'J'
                    db.aktualisiere_lagerplatz(neuer_lp)

            zeile.update({
                'transporttyp': eingabe_transporttyp.value or 'Nachschub',
                'zielplatz':    zielplatz_neu,
            })
            db.aktualisiere_transport(zeile)
            tabelle.rows = zeilen
            tabelle.update()
            dialog.close()
            ui.notify('Transport aktualisiert.', type='positive')

        with ui.row().classes('justify-end gap-2 mt-6 w-full'):
            ui.button('Abbrechen', on_click=dialog.close).props('flat')
            ui.button('Speichern', icon='save', on_click=speichern).props('color=primary')

    dialog.open()


# ---------------------------------------------------------------------------
# Dialog: Transport löschen (mit Bestätigung)
# ---------------------------------------------------------------------------
def dialog_transport_loeschen(auswahl: dict, zeilen: list, tabelle, zaehler_label):
    if not auswahl['zeile']:
        ui.notify('Bitte zuerst einen Transport auswählen.', type='warning')
        return
    snapshot = auswahl['zeile']
    original = next((z for z in zeilen if z.get('transport_nr') == snapshot.get('transport_nr')), None)
    if not original:
        ui.notify('Transport nicht gefunden.', type='negative')
        return

    with ui.dialog() as dialog, ui.card().classes('w-80'):
        ui.label('Transport löschen').classes('text-lg font-bold mb-2')
        ui.label(
            f'Soll der Transport „{original.get("transport_nr", "?")}" wirklich gelöscht werden?'
        ).classes('text-slate-600 mb-4')

        def bestaetigen():
            # Quellplatz-Bestand: Transport-KNZ zurücksetzen
            quellplatz = original.get('quellplatz', '')
            artikel_nr = original.get('artikel_nr', '')
            if quellplatz and artikel_nr:
                bestand = db.finde_bestandseintrag(quellplatz, artikel_nr)
                if bestand:
                    bestand['transport_knz'] = 'N'
                    db.aktualisiere_bestand(bestand)
            # Zielplatz-Lagerplatz: Transport-KNZ zurücksetzen
            zielplatz = original.get('zielplatz', '')
            if zielplatz:
                ziel_lp = db.finde_lagerplatz_nach_platz(zielplatz)
                if ziel_lp:
                    ziel_lp['transport_knz'] = 'N'
                    db.aktualisiere_lagerplatz(ziel_lp)
            db.loesche_transport(original.get('transport_nr', ''))
            zeilen.remove(original)
            auswahl['zeile'] = None
            tabelle.rows = zeilen
            tabelle.update()
            zaehler_label.set_text(str(len(zeilen)))
            dialog.close()
            ui.notify('Transport gelöscht.', type='positive')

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
    artikel_nr  = hole('artikel_nr')
    bezeichnung = hole('artikelbezeichnung')
    if not bezeichnung and artikel_nr:
        artikel = db.finde_artikel_nach_nummer(artikel_nr)
        if artikel:
            bezeichnung = str(artikel.get('bezeichnung', '') or '')
    typ = hole('transporttyp', 'Nachschub')
    if typ not in TRANSPORTTYP_OPTIONEN:
        typ = 'Nachschub'
    return {
        'transport_nr':      hole('transport_nr'),   # leer → wird im Import-Loop vergeben
        'transporttyp':      typ,
        'artikel_nr':        artikel_nr,
        'artikelbezeichnung':bezeichnung,
        'zustand':           hole('zustand', '0 – verfügbar'),
        'ist_menge':         hole('ist_menge', '0'),
        'quellplatz':        hole('quellplatz'),
        'zielplatz':         hole('zielplatz'),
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
    {'name': 'transport_nr',  'label': 'Transportnummer', 'field': 'transport_nr',  'align': 'left'},
    {'name': 'transporttyp',  'label': 'Transporttyp',    'field': 'transporttyp',  'align': 'left'},
    {'name': 'artikel_nr',    'label': 'Artikel Nr.',     'field': 'artikel_nr',    'align': 'left'},
    {'name': 'quellplatz',    'label': 'Quellplatz',      'field': 'quellplatz',    'align': 'left'},
    {'name': 'zielplatz',     'label': 'Zielplatz',       'field': 'zielplatz',     'align': 'left'},
    {'name': 'ist_menge',     'label': 'Ist-Menge',       'field': 'ist_menge',     'align': 'right'},
]


# ---------------------------------------------------------------------------
# Dialog: Transporte importieren (CSV / XLSX)
# ---------------------------------------------------------------------------
def dialog_transport_importieren(zeilen: list, tabelle, zaehler_label):
    vorschau_zeilen: list = []

    with ui.dialog() as dialog, ui.card().style('width: 820px; max-width: 96vw'):
        ui.label('Transporte importieren').classes('text-lg font-bold mb-2')

        with ui.row().classes('items-start gap-3 mb-4').style(
            'background:#f0f9ff; border:1px solid #bae6fd; border-radius:12px; padding:14px'
        ):
            ui.icon('info').style('color:#0284c7; font-size:20px; margin-top:2px')
            with ui.column().classes('gap-1'):
                ui.label('Unterstützte Formate: CSV (Semikolon) und XLSX').classes('text-sm font-semibold text-slate-700')
                ui.label('Erste Zeile muss die Spaltennamen enthalten.').classes('text-sm text-slate-500')
                ui.label('Pflichtfelder: transport_nr, artikel_nr').classes('text-sm text-slate-500')
                ui.label(f'Kopfzeile: {CSV_VORLAGE_KOPFZEILE}').classes('text-xs text-slate-400').style('word-break:break-all')
                ui.button(
                    'CSV-Vorlage herunterladen', icon='download',
                    on_click=lambda: speichere_csv_vorlage(CSV_VORLAGE_KOPFZEILE, 'vorlage_transporte.csv')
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
                        row_key='transport_nr',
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
            vorhandene_nummern = {z.get('transport_nr') for z in zeilen}
            neu = uebersprungen = 0
            for vz in vorschau_zeilen:
                # Fehlende Transportnummer automatisch vergeben (nach jedem DB-Insert korrekt)
                if not vz.get('transport_nr'):
                    vz['transport_nr'] = db.naechste_transport_nr()
                if vz['transport_nr'] in vorhandene_nummern:
                    uebersprungen += 1
                else:
                    zeilen.append(vz)
                    db.anlege_transport(vz)
                    vorhandene_nummern.add(vz['transport_nr'])
                    neu += 1
            tabelle.rows = zeilen
            tabelle.update()
            zaehler_label.set_text(str(len(zeilen)))
            dialog.close()
            meldung = f'{neu} Transport(e) importiert.'
            if uebersprungen:
                meldung += f' {uebersprungen} übersprungen (doppelte Transportnummer).'
            ui.notify(meldung, type='positive')

        with ui.row().classes('justify-end gap-2 mt-4 w-full'):
            ui.button('Abbrechen', on_click=dialog.close).props('flat')
            ui.button('Importieren', icon='upload', on_click=importieren_bestaetigen).props('color=teal')

    dialog.open()


# ---------------------------------------------------------------------------
# Hauptinhalt der Transport-Seite
# ---------------------------------------------------------------------------
def erstelle_transporte_seite():
    zeilen  = db.lade_transporte()
    auswahl = {'zeile': None}

    ui.label('Transporte').classes('seiten-titel')
    ui.label('Transporte erfassen, bearbeiten und importieren.').classes('seiten-untertitel')

    with ui.column().classes('karte w-full'):

        # Statistik-Boxen
        with ui.row().classes('statistik-raster w-full'):
            with ui.column().classes('statistik-box'):
                ui.label('Transporte gesamt').classes('statistik-beschriftung')
                zaehler_gesamt = ui.label(str(len(zeilen))).classes('statistik-wert')

            with ui.column().classes('statistik-box'):
                ui.label('Ausgewählt').classes('statistik-beschriftung')
                zaehler_auswahl = ui.label('–').classes('statistik-wert')

        # Werkzeugleiste
        with ui.row().classes('werkzeugleiste'):
            ui.button(
                'Anlegen', icon='add',
                on_click=lambda: dialog_transport_anlegen(zeilen, tabelle, zaehler_gesamt)
            ).props('color=primary')

            ui.button(
                'Bearbeiten', icon='edit',
                on_click=lambda: dialog_transport_bearbeiten(auswahl, zeilen, tabelle)
            ).props('outline')

            ui.button(
                'Löschen', icon='delete',
                on_click=lambda: dialog_transport_loeschen(auswahl, zeilen, tabelle, zaehler_gesamt)
            ).props('color=negative outline')

            ui.button(
                'Importieren', icon='upload',
                on_click=lambda: dialog_transport_importieren(zeilen, tabelle, zaehler_gesamt)
            ).props('color=teal')

        # Tabelle
        tabelle = ui.table(
            columns=TRANSPORT_SPALTEN,
            rows=zeilen,
            row_key='transport_nr',
            selection='single',
            pagination=15,
        ).classes('w-full').props('flat')

        # Leerer Zustand
        with tabelle.add_slot('no-data'):
            with ui.column().classes('items-center q-pa-xl gap-2'):
                ui.icon('local_shipping').style('font-size:48px; color:#94a3b8')
                ui.label('Noch keine Transporte vorhanden').classes('text-slate-500 font-semibold')
                ui.label('Erfasse einen neuen Transport über „Anlegen".').classes('text-slate-400 text-sm')

        # Auswahl-Ereignis
        def bei_auswahl(ereignis):
            ausgewaehlte = ereignis.args.get('rows', [])
            auswahl['zeile'] = ausgewaehlte[0] if ausgewaehlte else None
            zaehler_auswahl.set_text(
                auswahl['zeile'].get('transport_nr', '–') if auswahl['zeile'] else '–'
            )

        tabelle.on('selection', bei_auswahl)

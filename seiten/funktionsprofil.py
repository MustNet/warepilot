import datenbank as db
from nicegui import ui

ALLE_SEITEN = db.ALLE_SEITEN

# Seiten nach Abschnitten gruppiert (für übersichtliche Checkboxen)
SEITEN_GRUPPEN = [
    ('Hauptnavigation', ['dashboard', 'bestand']),
    ('Stammdaten',      ['stammdaten', 'artikel', 'lieferanten', 'kunden', 'lagerplatz']),
    ('Wareneingang',    ['wareneingang', 'einlagerungen']),
    ('Warenausgang',    ['warenausgang', 'auslagerung']),
    ('Transporte',      ['transporte', 'nachschub', 'umlagerungen']),
    ('Einstellungen',   ['einstellungen', 'personal', 'funktionsprofil', 'batchjob']),
]

PROFIL_SPALTEN = [
    {'name': 'name',         'label': 'Funktionsprofil', 'field': 'name',         'align': 'left', 'sortable': True},
    {'name': 'beschreibung', 'label': 'Beschreibung',    'field': 'beschreibung', 'align': 'left'},
    {'name': 'seiten_anzahl','label': 'Seiten',          'field': 'seiten_anzahl','align': 'left'},
]


def _seiten_anzahl(profil: dict) -> str:
    seiten = profil.get('seiten', [])
    if seiten == '__alle__':
        return 'Alle'
    return str(len(seiten))


def _profil_als_tabellenzeile(profil: dict) -> dict:
    return {
        'name':          profil.get('name', ''),
        'beschreibung':  profil.get('beschreibung', ''),
        'seiten_anzahl': _seiten_anzahl(profil),
    }


# ---------------------------------------------------------------------------
# Dialog: Profil anlegen / bearbeiten (geteilt)
# ---------------------------------------------------------------------------
def _dialog_profil_formular(titel: str, profil: dict | None, nach_speichern):
    bestehende_seiten: set = set()
    if profil:
        s = profil.get('seiten', [])
        bestehende_seiten = set(ALLE_SEITEN.keys()) if s == '__alle__' else set(s)

    with ui.dialog() as dialog, ui.card().style('width: 700px; max-width: 96vw; max-height: 90vh; overflow-y: auto'):
        ui.label(titel).classes('text-lg font-bold mb-4')

        with ui.row().classes('w-full gap-2'):
            eingabe_name         = ui.input('Funktionsprofil', value=profil.get('name', '')         if profil else '').classes('flex-1').props('placeholder="z. B. 1"')
            eingabe_beschreibung = ui.input('Beschreibung',    value=profil.get('beschreibung', '') if profil else '').classes('flex-1').props('placeholder="z. B. Lagermitarbeiter"')

        # Vollzugriff-Schalter
        vollzugriff_check = ui.checkbox(
            'Vollzugriff (alle Seiten)',
            value=(profil.get('seiten') == '__alle__') if profil else False,
        )

        ui.separator().classes('my-3')
        ui.label('Seitenzugriff').classes('text-sm font-semibold text-slate-600 mb-2')

        # Checkboxen pro Gruppe
        checkbox_refs: dict[str, ui.checkbox] = {}

        seiten_container = ui.column().classes('w-full gap-1')
        with seiten_container:
            for gruppe, schluessel_liste in SEITEN_GRUPPEN:
                ui.label(gruppe).classes('text-xs font-bold text-slate-400 mt-2')
                with ui.row().classes('flex-wrap gap-x-6 gap-y-1 ml-2'):
                    for schluessel in schluessel_liste:
                        bezeichnung = ALLE_SEITEN.get(schluessel, schluessel)
                        cb = ui.checkbox(
                            bezeichnung,
                            value=schluessel in bestehende_seiten,
                        )
                        checkbox_refs[schluessel] = cb

        # Vollzugriff aktiviert → alle Checkboxen setzen & sperren
        def bei_vollzugriff(aktiv: bool):
            for cb in checkbox_refs.values():
                cb.set_value(aktiv)
                cb.set_enabled(not aktiv)

        vollzugriff_check.on('update:model-value', lambda e: bei_vollzugriff(e.args))
        # Initialen Zustand anwenden
        if profil and profil.get('seiten') == '__alle__':
            bei_vollzugriff(True)

        def speichern():
            name = eingabe_name.value.strip()
            if not name:
                ui.notify('Bitte einen Profilnamen eingeben.', type='warning')
                return

            if vollzugriff_check.value:
                seiten = '__alle__'
            else:
                seiten = [k for k, cb in checkbox_refs.items() if cb.value]

            nach_speichern(dialog, name, eingabe_beschreibung.value.strip(), seiten)

        ui.separator().classes('my-3')
        with ui.row().classes('justify-end gap-2 w-full'):
            ui.button('Abbrechen', on_click=dialog.close).props('flat')
            ui.button('Speichern', icon='save', on_click=speichern).props('color=primary')

    dialog.open()


# ---------------------------------------------------------------------------
# Dialog: Profil anlegen
# ---------------------------------------------------------------------------
def dialog_profil_anlegen(zeilen: list, tabelle, zaehler_label):
    def nach_speichern(dialog, name, beschreibung, seiten):
        if db.finde_funktionsprofil(name):
            ui.notify(f'Ein Profil mit dem Namen „{name}" existiert bereits.', type='warning')
            return
        neues_profil = {'name': name, 'beschreibung': beschreibung, 'seiten': seiten}
        db.anlege_funktionsprofil(neues_profil)
        zeile = _profil_als_tabellenzeile(neues_profil)
        zeilen.append(zeile)
        tabelle.rows = zeilen
        tabelle.update()
        zaehler_label.set_text(str(len(zeilen)))
        dialog.close()
        ui.notify(f'Profil „{name}" angelegt.', type='positive')

    _dialog_profil_formular('Neues Funktionsprofil anlegen', None, nach_speichern)


# ---------------------------------------------------------------------------
# Dialog: Profil bearbeiten
# ---------------------------------------------------------------------------
def dialog_profil_bearbeiten(auswahl: dict, zeilen: list, tabelle):
    if not auswahl['zeile']:
        ui.notify('Bitte zuerst ein Profil auswählen.', type='warning')
        return
    snapshot = auswahl['zeile']
    tabellenzeile = next((z for z in zeilen if z.get('name') == snapshot.get('name')), None)
    if not tabellenzeile:
        ui.notify('Profil nicht gefunden.', type='negative')
        return
    profil = db.finde_funktionsprofil(tabellenzeile['name'])
    if not profil:
        ui.notify('Profil nicht gefunden.', type='negative')
        return

    def nach_speichern(dialog, name, beschreibung, seiten):
        profil['name']         = name
        profil['beschreibung'] = beschreibung
        profil['seiten']       = seiten
        db.aktualisiere_funktionsprofil(profil)
        tabellenzeile.update(_profil_als_tabellenzeile(profil))
        tabelle.rows = zeilen
        tabelle.update()
        dialog.close()
        ui.notify(f'Profil „{name}" aktualisiert.', type='positive')

    _dialog_profil_formular('Funktionsprofil bearbeiten', profil, nach_speichern)


# ---------------------------------------------------------------------------
# Dialog: Profil löschen
# ---------------------------------------------------------------------------
def dialog_profil_loeschen(auswahl: dict, zeilen: list, tabelle, zaehler_label):
    if not auswahl['zeile']:
        ui.notify('Bitte zuerst ein Profil auswählen.', type='warning')
        return
    snapshot = auswahl['zeile']
    tabellenzeile = next((z for z in zeilen if z.get('name') == snapshot.get('name')), None)
    if not tabellenzeile:
        ui.notify('Profil nicht gefunden.', type='negative')
        return

    with ui.dialog() as dialog, ui.card().classes('w-80'):
        ui.label('Profil löschen').classes('text-lg font-bold mb-2')
        ui.label(
            f'Soll das Profil „{tabellenzeile["name"]}" wirklich gelöscht werden?'
        ).classes('text-slate-600 mb-4')

        def bestaetigen():
            db.loesche_funktionsprofil(tabellenzeile.get('name', ''))
            zeilen.remove(tabellenzeile)
            auswahl['zeile'] = None
            tabelle.rows = zeilen
            tabelle.update()
            zaehler_label.set_text(str(len(zeilen)))
            dialog.close()
            ui.notify('Profil gelöscht.', type='positive')

        with ui.row().classes('justify-end gap-2 w-full'):
            ui.button('Abbrechen', on_click=dialog.close).props('flat')
            ui.button('Löschen', icon='delete', on_click=bestaetigen).props('color=negative')

    dialog.open()


# ---------------------------------------------------------------------------
# Hauptinhalt der Funktionsprofil-Seite
# ---------------------------------------------------------------------------
def erstelle_funktionsprofil_seite():
    # Tabellenzeilen aus globalen Profilen ableiten
    zeilen  = [_profil_als_tabellenzeile(p) for p in db.lade_funktionsprofile()]
    auswahl = {'zeile': None}

    ui.label('Funktionsprofile').classes('seiten-titel')
    ui.label('Zugriffsrechte je Profil festlegen – Seiten per Checkbox aktivieren.').classes('seiten-untertitel')

    with ui.column().classes('karte w-full'):

        with ui.row().classes('statistik-raster w-full'):
            with ui.column().classes('statistik-box'):
                ui.label('Profile gesamt').classes('statistik-beschriftung')
                zaehler_gesamt = ui.label(str(len(zeilen))).classes('statistik-wert')

            with ui.column().classes('statistik-box'):
                ui.label('Ausgewählt').classes('statistik-beschriftung')
                zaehler_auswahl = ui.label('–').classes('statistik-wert')

        with ui.row().classes('werkzeugleiste'):
            ui.button(
                'Anlegen', icon='add',
                on_click=lambda: dialog_profil_anlegen(zeilen, tabelle, zaehler_gesamt)
            ).props('color=primary')

            ui.button(
                'Bearbeiten', icon='edit',
                on_click=lambda: dialog_profil_bearbeiten(auswahl, zeilen, tabelle)
            ).props('outline')

            ui.button(
                'Löschen', icon='delete',
                on_click=lambda: dialog_profil_loeschen(auswahl, zeilen, tabelle, zaehler_gesamt)
            ).props('color=negative outline')

        tabelle = ui.table(
            columns=PROFIL_SPALTEN,
            rows=zeilen,
            row_key='name',
            selection='single',
            pagination=15,
        ).classes('w-full').props('flat')

        with tabelle.add_slot('no-data'):
            with ui.column().classes('items-center q-pa-xl gap-2'):
                ui.icon('manage_accounts').style('font-size:48px; color:#94a3b8')
                ui.label('Noch keine Funktionsprofile vorhanden').classes('text-slate-500 font-semibold')
                ui.label('Lege ein neues Profil über „Anlegen" an.').classes('text-slate-400 text-sm')

        def bei_auswahl(ereignis):
            ausgewaehlte = ereignis.args.get('rows', [])
            auswahl['zeile'] = ausgewaehlte[0] if ausgewaehlte else None
            zaehler_auswahl.set_text(
                auswahl['zeile'].get('name', '–') if auswahl['zeile'] else '–'
            )

        tabelle.on('selection', bei_auswahl)

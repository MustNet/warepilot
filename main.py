import multiprocessing
import sys
from pathlib import Path
import datenbank as db
from nicegui import app, native, ui
from seiten.artikel import erstelle_artikel_seite
from seiten.bestand import erstelle_bestand_seite
from seiten.lieferanten import erstelle_lieferanten_seite
from seiten.kunden import erstelle_kunden_seite
from seiten.lagerplatz import erstelle_lagerplatz_seite
from seiten.wareneingang import erstelle_wareneingang_seite
from seiten.warenausgang import erstelle_warenausgang_seite
from seiten.transporte import erstelle_transporte_seite
from seiten.personal import erstelle_personal_seite
from seiten.funktionsprofil import erstelle_funktionsprofil_seite
from seiten.einlagerungen import erstelle_einlagerungen_seite
from seiten.auslagerung import erstelle_auslagerung_seite
from seiten.nachschub import erstelle_nachschub_seite
from seiten.batchjob import erstelle_batchjob_seite
from seiten.umlagerungen import erstelle_umlagerungen_seite
from seiten.dashboard import erstelle_dashboard_seite

# Superuser-Zugangsdaten
SUPERUSER_NR       = '4711'
SUPERUSER_PASSWORT = '4711'


def resource_path(relative_path: str) -> str:
    base_path = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
    return str(base_path / relative_path)


# Statische Dateien bereitstellen
app.add_static_files('/symbole', resource_path('Icons'))
app.add_static_files('/static',  resource_path('static'))

# Navigationsdaten
NAVIGATIONSPUNKTE = [
    # (Schlüssel, Anzeigename, Icon, Unterpunkte)
    ('dashboard',     'Dashboard',     'dashboard',      []),
    ('stammdaten',    'Stammdaten',    'storage',        [
        ('artikel',      'Artikel',      'inventory_2'),
        ('lieferanten',  'Lieferanten',  'local_shipping'),
        ('kunden',       'Kunden',       'people'),
        ('lagerplatz',   'Lagerplatz',   'warehouse'),
    ]),
    ('bestand',       'Bestand',       'inventory',      []),
    ('wareneingang',  'Wareneingang',  'input',          [
        ('einlagerungen', 'Einlagerungen', 'move_to_inbox'),
    ]),
    ('warenausgang',  'Warenausgang',  'output',         [
        ('auslagerung', 'Auslagerung', 'outbox'),
    ]),
    ('transporte',    'Transporte',    'local_shipping', [
        ('nachschub',    'Nachschub',    'refresh'),
        ('umlagerungen', 'Umlagerungen', 'swap_horiz'),
    ]),
    ('einstellungen', 'Einstellungen', 'settings',       [
        ('personal',        'Personal',        'badge'),
        ('funktionsprofil', 'Funktionsprofil', 'manage_accounts'),
        ('batchjob',        'Batchjob',        'schedule'),
    ]),
]

ROUTEN = {
    'dashboard':       '/',
    'stammdaten':      '/stammdaten',
    'artikel':         '/stammdaten/artikel',
    'lieferanten':     '/stammdaten/lieferanten',
    'kunden':          '/stammdaten/kunden',
    'lagerplatz':      '/stammdaten/lagerplatz',
    'bestand':         '/bestand',
    'wareneingang':    '/wareneingang',
    'einlagerungen':   '/wareneingang/einlagerungen',
    'warenausgang':    '/warenausgang',
    'auslagerung':     '/warenausgang/auslagerung',
    'transporte':      '/transporte',
    'nachschub':       '/transporte/nachschub',
    'umlagerungen':    '/transporte/umlagerungen',
    'einstellungen':   '/einstellungen',
    'personal':        '/einstellungen/personal',
    'funktionsprofil': '/einstellungen/funktionsprofil',
    'batchjob':        '/einstellungen/batchjob',
}


# ---------------------------------------------------------------------------
# Sitzung prüfen – leitet bei fehlender Anmeldung zum Login weiter
# ---------------------------------------------------------------------------
def pruefe_sitzung() -> bool:
    if not app.storage.user.get('eingeloggt', False):
        ui.navigate.to('/login')
        return False
    return True


# ---------------------------------------------------------------------------
# Seitenleiste aufbauen (mit Zugriffsfilter)
# ---------------------------------------------------------------------------
def erstelle_seitenleiste(aktive_seite: str, erlaubte_seiten: set | None):
    with ui.column().classes('seitenleiste').style('flex-shrink:0'):

        # Logo-Bereich
        with ui.row().classes('seitenleiste-logo'):
            ui.image('/symbole/LogoWarePilot.png').style(
                'width:38px; height:38px; border-radius:10px; object-fit:contain;'
            )
            ui.label('WarePilot').classes('seitenleiste-logo-text')

        # Navigationseinträge
        with ui.column().classes('nav-bereich'):
            ui.label('Navigation').classes('nav-abschnitt-titel')

            for schluessel, bezeichnung, symbol, unterpunkte in NAVIGATIONSPUNKTE:
                # Prüfen ob Hauptpunkt oder mindestens ein Unterpunkt erlaubt ist
                unterpunkt_schluessel = [u[0] for u in unterpunkte]
                alle_schluessel = [schluessel] + unterpunkt_schluessel

                if erlaubte_seiten is not None:
                    if not any(s in erlaubte_seiten for s in alle_schluessel):
                        continue  # Gesamten Punkt ausblenden

                ist_aktiv  = aktive_seite == schluessel
                css_klasse = 'nav-eintrag aktiv' if ist_aktiv else 'nav-eintrag'
                ziel       = ROUTEN.get(schluessel, '/')

                with ui.row().classes(css_klasse).on('click', lambda z=ziel: ui.navigate.to(z)):
                    ui.html(f'<span class="material-icons nav-symbol">{symbol}</span>')
                    ui.label(bezeichnung)

                # Untermenü nur anzeigen wenn dieser Punkt oder ein Unterpunkt aktiv ist
                if unterpunkte and (ist_aktiv or aktive_seite in unterpunkt_schluessel):
                    with ui.column().classes('nav-untermenue'):
                        for u_schluessel, u_bezeichnung, u_symbol in unterpunkte:
                            if erlaubte_seiten is not None and u_schluessel not in erlaubte_seiten:
                                continue  # Einzelnen Unterpunkt ausblenden
                            u_aktiv = aktive_seite == u_schluessel
                            u_css   = 'nav-eintrag aktiv' if u_aktiv else 'nav-eintrag'
                            u_ziel  = ROUTEN.get(u_schluessel, '/')
                            with ui.row().classes(u_css).on('click', lambda z=u_ziel: ui.navigate.to(z)):
                                ui.html(f'<span class="material-icons nav-symbol">{u_symbol}</span>')
                                ui.label(u_bezeichnung)

        # Fußzeile: Benutzername + Abmelden
        with ui.column().classes('seitenleiste-fusszeile'):
            benutzer = app.storage.user.get('benutzer', {})
            benutzer_name = benutzer.get('name', '')
            if benutzer_name:
                ui.label(benutzer_name).classes('text-xs text-slate-400 px-3 pb-1')

            def abmelden():
                app.storage.user['eingeloggt'] = False
                app.storage.user['benutzer']   = {}
                ui.navigate.to('/login')

            with ui.row().classes('nav-eintrag').on('click', abmelden):
                ui.html('<span class="material-icons nav-symbol">logout</span>')
                ui.label('Abmelden')


# ---------------------------------------------------------------------------
# Kopfleiste aufbauen
# ---------------------------------------------------------------------------
def erstelle_kopfleiste(seitentitel: str):
    benutzer = app.storage.user.get('benutzer', {})
    initial  = benutzer.get('name', 'U')[:1].upper()

    with ui.row().classes('kopfleiste w-full'):
        ui.label(seitentitel).classes('kopfleiste-titel')
        ui.html('<div class="kopfleiste-suche"><input placeholder="Suchen …"/></div>')
        ui.html(
            f'<div style="width:36px;height:36px;border-radius:50%;'
            f'background:linear-gradient(135deg,#2563eb,#3b82f6);'
            f'display:flex;align-items:center;justify-content:center;'
            f'color:white;font-weight:700">{initial}</div>'
        )


# ---------------------------------------------------------------------------
# Seitenrahmen – gemeinsames Gerüst für alle Seiten
# ---------------------------------------------------------------------------
def seitenrahmen(aktive_seite: str, seitentitel: str):
    if not pruefe_sitzung():
        return ui.column()  # Leerer Container während Weiterleitung

    ui.add_head_html('<link rel="stylesheet" href="/static/style.css">')
    ui.add_head_html(
        '<link href="https://fonts.googleapis.com/icon?family=Material+Icons" rel="stylesheet">'
    )

    # Erlaubte Seiten für den aktuellen Benutzer ermitteln
    benutzer      = app.storage.user.get('benutzer', {})
    profil_name   = benutzer.get('funktionsprofil', '')
    erlaubte_seiten = db.hole_erlaubte_seiten(profil_name)

    aeusserer_rahmen = ui.row().classes('w-full').style('min-height:100vh; gap:0')
    with aeusserer_rahmen:
        erstelle_seitenleiste(aktive_seite, erlaubte_seiten)
        with ui.column().style('flex:1; min-width:0'):
            erstelle_kopfleiste(seitentitel)
            inhaltsbereich = ui.column().classes('inhaltsbereich w-full')

    return inhaltsbereich


# ---------------------------------------------------------------------------
# Hilfsfunktion: Platzhalterseite erstellen
# ---------------------------------------------------------------------------
def platzhalter_seite(schluessel: str, titel: str, untertitel: str = ''):
    @ui.page(ROUTEN[schluessel])
    def _seite():
        with seitenrahmen(schluessel, titel):
            ui.label(titel).classes('seiten-titel')
            if untertitel:
                ui.label(untertitel).classes('seiten-untertitel')
            with ui.column().classes('karte'):
                ui.label('Seite in Entwicklung.').classes('text-slate-400')
    return _seite


# ---------------------------------------------------------------------------
# Login-Seite
# ---------------------------------------------------------------------------
@ui.page('/login')
def seite_login():
    ui.add_head_html('<link rel="stylesheet" href="/static/style.css">')
    ui.add_head_html(
        '<link href="https://fonts.googleapis.com/icon?family=Material+Icons" rel="stylesheet">'
    )

    with ui.column().classes('items-center justify-center').style(
        'min-height:100vh; width:100%; background:#f1f5f9;'
    ):
        with ui.card().style('width:420px; padding:40px; border-radius:16px'):

            # Logo + Titel
            with ui.row().classes('items-center gap-3 mb-6'):
                ui.image('/symbole/LogoWarePilot.png').style(
                    'width:44px; height:44px; border-radius:10px; object-fit:contain;'
                )
                ui.label('WarePilot').style(
                    'font-size:26px; font-weight:800; color:#1e293b'
                )

            ui.label('Anmelden').style(
                'font-size:18px; font-weight:700; color:#1e293b; margin-bottom:4px'
            )
            ui.label('Personalnummer und Passwort eingeben.').classes('text-slate-400 text-sm mb-4')

            eingabe_nr       = ui.input('Personalnummer').classes('w-full')
            eingabe_passwort = ui.input('Passwort').classes('w-full').props('type=password')

            fehler_label = ui.label('').classes('text-red-500 text-sm mt-1')

            def anmelden():
                nr       = str(eingabe_nr.value or '').strip()
                passwort = str(eingabe_passwort.value or '').strip()

                if not nr or not passwort:
                    fehler_label.set_text('Bitte Personalnummer und Passwort eingeben.')
                    return

                # ── Superuser ──────────────────────────────────────────────
                if nr == SUPERUSER_NR and passwort == SUPERUSER_PASSWORT:
                    app.storage.user['eingeloggt'] = True
                    app.storage.user['benutzer']   = {
                        'personal_nr':     SUPERUSER_NR,
                        'name':            'Superuser',
                        'funktionsprofil': '',   # kein Filter = Vollzugriff
                    }
                    ui.navigate.to('/')
                    return

                # ── Regulärer Benutzer (Passwort = Personalnummer) ─────────
                person = db.finde_personal_nach_nummer(nr)
                if not person:
                    fehler_label.set_text('Personalnummer nicht gefunden.')
                    return
                if passwort != nr:
                    fehler_label.set_text('Passwort falsch.')
                    return

                app.storage.user['eingeloggt'] = True
                app.storage.user['benutzer']   = {
                    'personal_nr':     person.get('personal_nr', ''),
                    'name':            person.get('name', ''),
                    'funktionsprofil': person.get('funktionsprofil', ''),
                }
                ui.navigate.to('/')

            eingabe_passwort.on('keydown.enter', lambda: anmelden())

            ui.button('Anmelden', icon='login', on_click=anmelden).props(
                'color=primary'
            ).classes('w-full mt-4').style('height:44px; font-size:15px')


# ---------------------------------------------------------------------------
# Seiten
# ---------------------------------------------------------------------------
@ui.page('/')
def seite_dashboard():
    if not app.storage.user.get('eingeloggt', False):
        ui.navigate.to('/login')
        return
    with seitenrahmen('dashboard', 'Dashboard'):
        erstelle_dashboard_seite()

@ui.page('/stammdaten')
def seite_stammdaten():
    if not app.storage.user.get('eingeloggt', False):
        ui.navigate.to('/login')
        return
    with seitenrahmen('stammdaten', 'Stammdaten'):
        ui.label('Stammdaten').classes('seiten-titel')
        ui.label('Wähle links eine Unterkategorie.').classes('seiten-untertitel')

@ui.page(ROUTEN['artikel'])
def seite_artikel():
    if not app.storage.user.get('eingeloggt', False):
        ui.navigate.to('/login')
        return
    with seitenrahmen('artikel', 'Artikel'):
        erstelle_artikel_seite()

@ui.page(ROUTEN['lieferanten'])
def seite_lieferanten():
    if not app.storage.user.get('eingeloggt', False):
        ui.navigate.to('/login')
        return
    with seitenrahmen('lieferanten', 'Lieferanten'):
        erstelle_lieferanten_seite()

@ui.page(ROUTEN['kunden'])
def seite_kunden():
    if not app.storage.user.get('eingeloggt', False):
        ui.navigate.to('/login')
        return
    with seitenrahmen('kunden', 'Kunden'):
        erstelle_kunden_seite()

@ui.page(ROUTEN['lagerplatz'])
def seite_lagerplatz():
    if not app.storage.user.get('eingeloggt', False):
        ui.navigate.to('/login')
        return
    with seitenrahmen('lagerplatz', 'Lagerplatz'):
        erstelle_lagerplatz_seite()

@ui.page(ROUTEN['bestand'])
def seite_bestand():
    if not app.storage.user.get('eingeloggt', False):
        ui.navigate.to('/login')
        return
    with seitenrahmen('bestand', 'Bestand'):
        erstelle_bestand_seite()

@ui.page(ROUTEN['wareneingang'])
def seite_wareneingang():
    if not app.storage.user.get('eingeloggt', False):
        ui.navigate.to('/login')
        return
    with seitenrahmen('wareneingang', 'Wareneingang'):
        erstelle_wareneingang_seite()

@ui.page(ROUTEN['einlagerungen'])
def seite_einlagerungen():
    if not app.storage.user.get('eingeloggt', False):
        ui.navigate.to('/login')
        return
    with seitenrahmen('einlagerungen', 'Einlagerungen'):
        erstelle_einlagerungen_seite()

@ui.page(ROUTEN['warenausgang'])
def seite_warenausgang():
    if not app.storage.user.get('eingeloggt', False):
        ui.navigate.to('/login')
        return
    with seitenrahmen('warenausgang', 'Warenausgang'):
        erstelle_warenausgang_seite()

@ui.page(ROUTEN['auslagerung'])
def seite_auslagerung():
    if not app.storage.user.get('eingeloggt', False):
        ui.navigate.to('/login')
        return
    with seitenrahmen('auslagerung', 'Auslagerung'):
        erstelle_auslagerung_seite()

@ui.page(ROUTEN['transporte'])
def seite_transporte():
    if not app.storage.user.get('eingeloggt', False):
        ui.navigate.to('/login')
        return
    with seitenrahmen('transporte', 'Transporte'):
        erstelle_transporte_seite()

@ui.page(ROUTEN['nachschub'])
def seite_nachschub():
    if not app.storage.user.get('eingeloggt', False):
        ui.navigate.to('/login')
        return
    with seitenrahmen('nachschub', 'Nachschub'):
        erstelle_nachschub_seite()

@ui.page(ROUTEN['umlagerungen'])
def seite_umlagerungen():
    if not app.storage.user.get('eingeloggt', False):
        ui.navigate.to('/login')
        return
    with seitenrahmen('umlagerungen', 'Umlagerungen'):
        erstelle_umlagerungen_seite()

@ui.page('/einstellungen')
def seite_einstellungen():
    if not app.storage.user.get('eingeloggt', False):
        ui.navigate.to('/login')
        return
    with seitenrahmen('einstellungen', 'Einstellungen'):
        ui.label('Einstellungen').classes('seiten-titel')
        ui.label('Wähle links eine Unterkategorie.').classes('seiten-untertitel')

@ui.page(ROUTEN['personal'])
def seite_personal():
    if not app.storage.user.get('eingeloggt', False):
        ui.navigate.to('/login')
        return
    with seitenrahmen('personal', 'Personal'):
        erstelle_personal_seite()

@ui.page(ROUTEN['funktionsprofil'])
def seite_funktionsprofil():
    if not app.storage.user.get('eingeloggt', False):
        ui.navigate.to('/login')
        return
    with seitenrahmen('funktionsprofil', 'Funktionsprofil'):
        erstelle_funktionsprofil_seite()

@ui.page(ROUTEN['batchjob'])
def seite_batchjob():
    if not app.storage.user.get('eingeloggt', False):
        ui.navigate.to('/login')
        return
    with seitenrahmen('batchjob', 'Batchjob'):
        erstelle_batchjob_seite()


# ---------------------------------------------------------------------------
# Programmstart
# ---------------------------------------------------------------------------
def _startup():
    db.initialisiere_datenbank()

app.on_startup(_startup)

if __name__ == '__main__':
    multiprocessing.freeze_support()
    ui.run(
        native=True,
        reload=False,
        title='WarePilot',
        log_config=None,
        port=native.find_open_port(),
        window_size=(1280, 800),
        storage_secret='warepilot-ihk-2024',
    )

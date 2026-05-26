import threading
import time
from datetime import datetime

from nicegui import ui

from seiten.nachschub_logik import fuehre_nachschub_durch

# ---------------------------------------------------------------------------
# Globaler Batch-Timer-Zustand (läuft app-weit, unabhängig von der Seite)
# ---------------------------------------------------------------------------
_stop_event                              = threading.Event()
_batch_thread: list[threading.Thread | None] = [None]
_batch_laeuft                            = [False]
_batch_info                              = {'text': ''}
_batch_interval_sek: list[float]         = [60.0]
_naechster_lauf_ts: list[float]          = [0.0]   # Unix-Timestamp des nächsten Laufs

# Globales Protokoll – jeder automatische Lauf hängt einen Eintrag an
_protokoll_eintraege: list[dict] = []   # {'zeit': str, 'anzahl': int, 'zeilen': list[str]}


def _thread_funktion(interval_sek: float):
    """Läuft im Hintergrund und ruft den Batch alle interval_sek Sekunden auf."""
    while not _stop_event.wait(interval_sek):
        _naechster_lauf_ts[0] = time.time() + interval_sek
        n, protokoll = fuehre_nachschub_durch()
        _protokoll_eintraege.append({
            'zeit':   datetime.now().strftime('%H:%M:%S'),
            'anzahl': n,
            'zeilen': protokoll,
        })


def _starte_batch(interval_sek: float, info_text: str):
    """Startet den Batch-Thread (stoppt vorherigen falls vorhanden)."""
    _stoppe_batch()
    _batch_info['text']      = info_text
    _batch_interval_sek[0]   = interval_sek
    _naechster_lauf_ts[0]    = time.time() + interval_sek
    _stop_event.clear()
    t = threading.Thread(target=_thread_funktion, args=(interval_sek,), daemon=True)
    _batch_thread[0] = t
    _batch_laeuft[0] = True
    t.start()


def _stoppe_batch():
    """Stoppt den laufenden Batch-Thread."""
    _stop_event.set()
    if _batch_thread[0] and _batch_thread[0].is_alive():
        _batch_thread[0].join(timeout=2)
    _batch_thread[0]      = None
    _batch_laeuft[0]      = False
    _batch_info['text']   = ''
    _naechster_lauf_ts[0] = 0.0


# ---------------------------------------------------------------------------
# Batchjob-Seite
# ---------------------------------------------------------------------------
def erstelle_batchjob_seite():
    ui.label('Batchjob').classes('seiten-titel')
    ui.label(
        'Automatische Nachschub-Logik konfigurieren und steuern. '
        'Der Batch prüft alle Artikel und erstellt Nachschub-Transporte wenn nötig.'
    ).classes('seiten-untertitel')

    with ui.column().classes('karte w-full gap-4'):

        # ── Konfiguration ──────────────────────────────────────────────────
        ui.label('Intervall-Konfiguration').classes('text-sm font-semibold text-slate-600 mb-1')

        with ui.row().classes('w-full gap-3 items-end'):
            eingabe_interval = ui.number('Wert', value=60, min=1, precision=0).classes('flex-1')
            eingabe_einheit  = ui.select(
                ['Sekunden', 'Minuten'], label='Einheit', value='Sekunden'
            ).classes('flex-1')

        # ── Status + Countdown ─────────────────────────────────────────────
        ist_aktiv   = _batch_laeuft[0]
        status_info = _batch_info['text'] if ist_aktiv else 'Gestoppt'

        with ui.row().classes('items-center gap-2 mt-1'):
            status_dot = ui.html(
                f'<span style="width:10px;height:10px;border-radius:50%;display:inline-block;'
                f'background:{"#16a34a" if ist_aktiv else "#94a3b8"}"></span>'
            )
            status_label = ui.label(
                f'Status: {status_info}'
            ).classes('text-sm font-semibold ' + ('text-green-600' if ist_aktiv else 'text-slate-400'))

        countdown_label = ui.label('').classes('text-xs text-slate-400 font-mono ml-4')
        if not ist_aktiv:
            countdown_label.set_visibility(False)

        ui.separator()

        # ── Steuerung ──────────────────────────────────────────────────────
        ui.label('Steuerung').classes('text-sm font-semibold text-slate-600 mb-1')

        # ── Protokoll-Container ────────────────────────────────────────────
        protokoll_container = ui.column().classes('w-full gap-1 mt-2')

        # Bereits vorhandene Einträge beim Öffnen der Seite rendern
        bekannte_anzahl = [len(_protokoll_eintraege)]

        def _render_eintrag(eintrag: dict):
            farbe = 'text-green-600' if eintrag['anzahl'] > 0 else 'text-slate-500'
            with ui.column().classes('w-full gap-0').style(
                'border-left: 3px solid #e2e8f0; padding-left: 10px; margin-bottom: 6px'
            ):
                ui.label(
                    f'[{eintrag["zeit"]}]  {eintrag["anzahl"]} Transport(e) erstellt'
                ).classes(f'text-xs font-semibold {farbe}')
                for z in eintrag['zeilen']:
                    ui.label(z).classes('text-xs text-slate-500 font-mono leading-tight')

        def _render_alle():
            protokoll_container.clear()
            with protokoll_container:
                if not _protokoll_eintraege:
                    ui.label('Noch keine automatischen Läufe protokolliert.').classes(
                        'text-xs text-slate-400 italic'
                    )
                else:
                    for eintrag in reversed(_protokoll_eintraege):   # neueste oben
                        _render_eintrag(eintrag)

        _render_alle()

        def manuell_ausfuehren():
            n, protokoll = fuehre_nachschub_durch()
            eintrag = {
                'zeit':   datetime.now().strftime('%H:%M:%S') + ' ✋',
                'anzahl': n,
                'zeilen': protokoll,
            }
            _protokoll_eintraege.append(eintrag)
            bekannte_anzahl[0] = len(_protokoll_eintraege)
            _render_alle()
            if n > 0:
                ui.notify(f'{n} Nachschub-Transport(e) erstellt.', type='positive')
            else:
                ui.notify('Kein Nachschub erforderlich.', type='info')

        def timer_starten():
            try:
                val = float(eingabe_interval.value or 60)
            except (ValueError, TypeError):
                val = 60.0
            einheit      = eingabe_einheit.value or 'Sekunden'
            interval_sek = val * 60 if einheit == 'Minuten' else val
            info_text    = f'alle {int(val)} {einheit}'
            _starte_batch(interval_sek, info_text)

            status_dot.set_content(
                '<span style="width:10px;height:10px;border-radius:50%;display:inline-block;'
                'background:#16a34a"></span>'
            )
            status_label.set_text(f'Status: Aktiv ({info_text})')
            status_label.classes('text-green-600', remove='text-slate-400')
            countdown_label.set_visibility(True)
            btn_starten.set_enabled(False)
            btn_stoppen.set_enabled(True)
            ui.notify(f'Batch gestartet – Intervall: {int(val)} {einheit}', type='positive')

        def timer_stoppen():
            _stoppe_batch()
            status_dot.set_content(
                '<span style="width:10px;height:10px;border-radius:50%;display:inline-block;'
                'background:#94a3b8"></span>'
            )
            status_label.set_text('Status: Gestoppt')
            status_label.classes('text-slate-400', remove='text-green-600')
            countdown_label.set_visibility(False)
            btn_starten.set_enabled(True)
            btn_stoppen.set_enabled(False)
            ui.notify('Batch gestoppt.', type='warning')

        with ui.row().classes('werkzeugleiste'):
            ui.button(
                'Einmalig ausführen', icon='play_arrow',
                on_click=manuell_ausfuehren,
            ).props('color=primary')

            btn_starten = ui.button(
                'Automatisch starten', icon='schedule',
                on_click=timer_starten,
            ).props('color=teal')

            btn_stoppen = ui.button(
                'Stoppen', icon='stop',
                on_click=timer_stoppen,
            ).props('color=negative outline')

            btn_starten.set_enabled(not ist_aktiv)
            btn_stoppen.set_enabled(ist_aktiv)

        ui.separator()

        # ── Protokoll-Überschrift ──────────────────────────────────────────
        ui.label('Protokoll (automatische Läufe – neueste zuerst)').classes(
            'text-sm font-semibold text-slate-600 mb-1'
        )

        # ── UI-Timer: Countdown + Protokoll-Polling ────────────────────────
        def tick():
            # Countdown aktualisieren
            if _batch_laeuft[0] and _naechster_lauf_ts[0] > 0:
                verbleibend = max(0.0, _naechster_lauf_ts[0] - time.time())
                countdown_label.set_text(f'⏱ Nächster Lauf in {int(verbleibend)} Sekunden')
            else:
                countdown_label.set_text('')

            # Neue Protokoll-Einträge erkennen und rendern
            aktuell = len(_protokoll_eintraege)
            if aktuell != bekannte_anzahl[0]:
                bekannte_anzahl[0] = aktuell
                _render_alle()

        ui.timer(1.0, tick)

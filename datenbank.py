import json
import shutil
import sqlite3
import sys
from contextlib import contextmanager
from decimal import Decimal, InvalidOperation
from pathlib import Path


def _basis_pfad() -> Path:
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _ressourcen_pfad(name: str) -> Path:
    return Path(getattr(sys, '_MEIPASS', _basis_pfad())) / name


DATENBANKPFAD = str(_basis_pfad() / 'warepilot.db')
NUMERISCHE_TEXTFELDER = {
    'lagermenge',
    'min_menge_pal_kplatz',
    'max_menge_pal_kplatz',
    'min_menge_pal_reserve',
    'max_menge_pal_reserve',
    'menge_palette',
    'menge',
    'soll_menge',
    'ist_menge',
}


@contextmanager
def _verbindung():
    conn = sqlite3.connect(DATENBANKPFAD)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA journal_mode=WAL')
    conn.execute('PRAGMA foreign_keys=ON')
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _als_dict(row) -> dict:
    return _normalisiere_zahlen_in_zeile(dict(row))


def formatiere_zahlwert(wert, standard: str = '0') -> str:
    text = str(wert or '').strip()
    if not text:
        return standard

    normalisiert = text.replace(',', '.')
    try:
        zahl = Decimal(normalisiert)
    except InvalidOperation:
        return text

    if zahl == zahl.to_integral():
        return format(zahl.quantize(Decimal('1')), 'f')

    text = format(zahl.normalize(), 'f')
    if '.' in text:
        text = text.rstrip('0').rstrip('.')
    return text or standard


def _normalisiere_zahlen_in_zeile(zeile: dict) -> dict:
    for feld in NUMERISCHE_TEXTFELDER:
        if feld in zeile:
            zeile[feld] = formatiere_zahlwert(zeile.get(feld))
    return zeile


# ---------------------------------------------------------------------------
# Initialisierung
# ---------------------------------------------------------------------------
def initialisiere_datenbank():
    ziel = Path(DATENBANKPFAD)
    vorlage = _ressourcen_pfad('warepilot.db')
    if not ziel.exists() and vorlage.exists() and vorlage != ziel:
        shutil.copy2(vorlage, ziel)

    with _verbindung() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS artikel (
                artikel_nr              TEXT PRIMARY KEY,
                bezeichnung             TEXT DEFAULT '',
                kurzbezeichnung         TEXT DEFAULT '',
                lagermenge              TEXT DEFAULT '0',
                min_menge_pal_kplatz    TEXT DEFAULT '0',
                max_menge_pal_kplatz    TEXT DEFAULT '0',
                min_menge_pal_reserve   TEXT DEFAULT '0',
                max_menge_pal_reserve   TEXT DEFAULT '0',
                menge_palette           TEXT DEFAULT '0',
                iso_einheit             TEXT DEFAULT 'STK',
                angelegt_von            TEXT DEFAULT '',
                geaendert_von           TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS lieferanten (
                lieferanten_nr  TEXT PRIMARY KEY,
                name            TEXT DEFAULT '',
                adresse         TEXT DEFAULT '',
                plz             TEXT DEFAULT '',
                ort             TEXT DEFAULT '',
                land            TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS kunden (
                kunden_nr   TEXT PRIMARY KEY,
                name        TEXT DEFAULT '',
                adresse     TEXT DEFAULT '',
                plz         TEXT DEFAULT '',
                ort         TEXT DEFAULT '',
                land        TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS lagerplatz (
                platz           TEXT PRIMARY KEY,
                platztyp        TEXT DEFAULT '',
                platzbezeichnung TEXT DEFAULT '',
                bereich         TEXT DEFAULT '',
                belegt          TEXT DEFAULT 'Nein',
                transport_knz   TEXT DEFAULT 'N'
            );
            CREATE TABLE IF NOT EXISTS bestand (
                id                  INTEGER PRIMARY KEY AUTOINCREMENT,
                platz               TEXT DEFAULT '',
                artikel_nr          TEXT DEFAULT '',
                bezeichnung         TEXT DEFAULT '',
                nve                 TEXT DEFAULT '',
                menge               TEXT DEFAULT '0',
                iso_einheit         TEXT DEFAULT 'STK',
                zustand             TEXT DEFAULT '0 – verfügbar',
                transport_knz       TEXT DEFAULT 'N',
                kommissionier_knz   TEXT DEFAULT 'N',
                auslager_knz        TEXT DEFAULT 'N'
            );
            CREATE TABLE IF NOT EXISTS personal (
                personal_nr     TEXT PRIMARY KEY,
                name            TEXT DEFAULT '',
                funktionsprofil TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS funktionsprofil (
                name            TEXT PRIMARY KEY,
                beschreibung    TEXT DEFAULT '',
                seiten          TEXT DEFAULT '[]'
            );
            CREATE TABLE IF NOT EXISTS wareneingang (
                we_nr               TEXT PRIMARY KEY,
                lieferanten_nr      TEXT DEFAULT '',
                lieferschein_nr     TEXT DEFAULT '',
                artikel_nr          TEXT DEFAULT '',
                artikelbezeichnung  TEXT DEFAULT '',
                soll_menge          TEXT DEFAULT '0',
                ist_menge           TEXT DEFAULT '0',
                ladehilfsmittel     TEXT DEFAULT 'Palette',
                zustand             TEXT DEFAULT '0 – verfügbar',
                reservierter_platz  TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS warenausgang (
                wa_nr                       TEXT PRIMARY KEY,
                kunden_nr                   TEXT DEFAULT '',
                referenz_nr                 TEXT DEFAULT '',
                artikel_nr                  TEXT DEFAULT '',
                artikelbezeichnung          TEXT DEFAULT '',
                soll_menge                  TEXT DEFAULT '0',
                ist_menge                   TEXT DEFAULT '0',
                zustand                     TEXT DEFAULT '0 – verfügbar',
                reservierter_bestand_platz  TEXT DEFAULT '',
                auslager_typ                TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS transporte (
                transport_nr        TEXT PRIMARY KEY,
                artikel_nr          TEXT DEFAULT '',
                artikelbezeichnung  TEXT DEFAULT '',
                zustand             TEXT DEFAULT '0 – verfügbar',
                ist_menge           TEXT DEFAULT '0',
                quellplatz          TEXT DEFAULT '',
                zielplatz           TEXT DEFAULT '',
                transporttyp        TEXT DEFAULT 'Nachschub'
            );
        """)
        # Migration: Spalte transporttyp nachrüsten falls sie noch nicht existiert
        try:
            conn.execute("ALTER TABLE transporte ADD COLUMN transporttyp TEXT DEFAULT 'Nachschub'")
        except Exception:
            pass  # Spalte existiert bereits
        # Migration: Spalte kunden_nr in warenausgang nachrüsten
        try:
            conn.execute("ALTER TABLE warenausgang ADD COLUMN kunden_nr TEXT DEFAULT ''")
        except Exception:
            pass  # Spalte existiert bereits


# ---------------------------------------------------------------------------
# Artikel
# ---------------------------------------------------------------------------
def lade_artikel() -> list[dict]:
    with _verbindung() as conn:
        return [_als_dict(r) for r in conn.execute('SELECT * FROM artikel ORDER BY artikel_nr')]


def anlege_artikel(z: dict):
    _normalisiere_zahlen_in_zeile(z)
    with _verbindung() as conn:
        conn.execute(
            'INSERT OR IGNORE INTO artikel VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
            (z.get('artikel_nr', ''), z.get('bezeichnung', ''), z.get('kurzbezeichnung', ''),
             z.get('lagermenge', '0'), z.get('min_menge_pal_kplatz', '0'),
             z.get('max_menge_pal_kplatz', '0'), z.get('min_menge_pal_reserve', '0'),
             z.get('max_menge_pal_reserve', '0'), z.get('menge_palette', '0'),
             z.get('iso_einheit', 'STK'), z.get('angelegt_von', ''), z.get('geaendert_von', '')),
        )


def aktualisiere_artikel(z: dict):
    _normalisiere_zahlen_in_zeile(z)
    with _verbindung() as conn:
        conn.execute(
            '''UPDATE artikel SET bezeichnung=?, kurzbezeichnung=?, lagermenge=?,
               min_menge_pal_kplatz=?, max_menge_pal_kplatz=?, min_menge_pal_reserve=?,
               max_menge_pal_reserve=?, menge_palette=?, iso_einheit=?,
               angelegt_von=?, geaendert_von=? WHERE artikel_nr=?''',
            (z.get('bezeichnung', ''), z.get('kurzbezeichnung', ''), z.get('lagermenge', '0'),
             z.get('min_menge_pal_kplatz', '0'), z.get('max_menge_pal_kplatz', '0'),
             z.get('min_menge_pal_reserve', '0'), z.get('max_menge_pal_reserve', '0'),
             z.get('menge_palette', '0'), z.get('iso_einheit', 'STK'),
             z.get('angelegt_von', ''), z.get('geaendert_von', ''), z.get('artikel_nr', '')),
        )


def loesche_artikel(artikel_nr: str):
    with _verbindung() as conn:
        conn.execute('DELETE FROM artikel WHERE artikel_nr=?', (artikel_nr,))


# ---------------------------------------------------------------------------
# Lieferanten
# ---------------------------------------------------------------------------
def lade_lieferanten() -> list[dict]:
    with _verbindung() as conn:
        return [_als_dict(r) for r in conn.execute('SELECT * FROM lieferanten ORDER BY lieferanten_nr')]


def anlege_lieferant(z: dict):
    with _verbindung() as conn:
        conn.execute(
            'INSERT OR IGNORE INTO lieferanten VALUES (?,?,?,?,?,?)',
            (z.get('lieferanten_nr', ''), z.get('name', ''), z.get('adresse', ''),
             z.get('plz', ''), z.get('ort', ''), z.get('land', '')),
        )


def aktualisiere_lieferant(z: dict):
    with _verbindung() as conn:
        conn.execute(
            'UPDATE lieferanten SET name=?, adresse=?, plz=?, ort=?, land=? WHERE lieferanten_nr=?',
            (z.get('name', ''), z.get('adresse', ''), z.get('plz', ''),
             z.get('ort', ''), z.get('land', ''), z.get('lieferanten_nr', '')),
        )


def loesche_lieferant(lieferanten_nr: str):
    with _verbindung() as conn:
        conn.execute('DELETE FROM lieferanten WHERE lieferanten_nr=?', (lieferanten_nr,))


# ---------------------------------------------------------------------------
# Kunden
# ---------------------------------------------------------------------------
def lade_kunden() -> list[dict]:
    with _verbindung() as conn:
        return [_als_dict(r) for r in conn.execute('SELECT * FROM kunden ORDER BY kunden_nr')]


def anlege_kunde(z: dict):
    with _verbindung() as conn:
        conn.execute(
            'INSERT OR IGNORE INTO kunden VALUES (?,?,?,?,?,?)',
            (z.get('kunden_nr', ''), z.get('name', ''), z.get('adresse', ''),
             z.get('plz', ''), z.get('ort', ''), z.get('land', '')),
        )


def aktualisiere_kunde(z: dict):
    with _verbindung() as conn:
        conn.execute(
            'UPDATE kunden SET name=?, adresse=?, plz=?, ort=?, land=? WHERE kunden_nr=?',
            (z.get('name', ''), z.get('adresse', ''), z.get('plz', ''),
             z.get('ort', ''), z.get('land', ''), z.get('kunden_nr', '')),
        )


def loesche_kunde(kunden_nr: str):
    with _verbindung() as conn:
        conn.execute('DELETE FROM kunden WHERE kunden_nr=?', (kunden_nr,))


# ---------------------------------------------------------------------------
# Lagerplatz
# ---------------------------------------------------------------------------
def lade_lagerplaetze() -> list[dict]:
    with _verbindung() as conn:
        return [_als_dict(r) for r in conn.execute('SELECT * FROM lagerplatz ORDER BY platz')]


def anlege_lagerplatz(z: dict):
    with _verbindung() as conn:
        conn.execute(
            'INSERT OR IGNORE INTO lagerplatz VALUES (?,?,?,?,?,?)',
            (z.get('platz', ''), z.get('platztyp', ''), z.get('platzbezeichnung', ''),
             z.get('bereich', ''), z.get('belegt', 'Nein'), z.get('transport_knz', 'N')),
        )


def aktualisiere_lagerplatz(z: dict):
    with _verbindung() as conn:
        conn.execute(
            '''UPDATE lagerplatz SET platztyp=?, platzbezeichnung=?, bereich=?,
               belegt=?, transport_knz=? WHERE platz=?''',
            (z.get('platztyp', ''), z.get('platzbezeichnung', ''), z.get('bereich', ''),
             z.get('belegt', 'Nein'), z.get('transport_knz', 'N'), z.get('platz', '')),
        )


def loesche_lagerplatz(platz: str):
    with _verbindung() as conn:
        conn.execute('DELETE FROM lagerplatz WHERE platz=?', (platz,))


# ---------------------------------------------------------------------------
# Bestand  (auto-increment ID – wird als 'id' im Dict geführt)
# ---------------------------------------------------------------------------
def lade_bestand() -> list[dict]:
    with _verbindung() as conn:
        return [_als_dict(r) for r in conn.execute('SELECT * FROM bestand ORDER BY platz, artikel_nr')]


def anlege_bestand(z: dict) -> int:
    _normalisiere_zahlen_in_zeile(z)
    """Legt einen neuen Bestandseintrag an und gibt die generierte ID zurück."""
    with _verbindung() as conn:
        cur = conn.execute(
            '''INSERT INTO bestand
               (platz, artikel_nr, bezeichnung, nve, menge, iso_einheit,
                zustand, transport_knz, kommissionier_knz, auslager_knz)
               VALUES (?,?,?,?,?,?,?,?,?,?)''',
            (z.get('platz', ''), z.get('artikel_nr', ''), z.get('bezeichnung', ''),
             z.get('nve', ''), z.get('menge', '0'), z.get('iso_einheit', 'STK'),
             z.get('zustand', '0 – verfügbar'), z.get('transport_knz', 'N'),
             z.get('kommissionier_knz', 'N'), z.get('auslager_knz', 'N')),
        )
        return cur.lastrowid


def aktualisiere_bestand(z: dict):
    _normalisiere_zahlen_in_zeile(z)
    """Aktualisiert einen Bestandseintrag anhand der ID."""
    with _verbindung() as conn:
        conn.execute(
            '''UPDATE bestand SET platz=?, artikel_nr=?, bezeichnung=?, nve=?, menge=?,
               iso_einheit=?, zustand=?, transport_knz=?, kommissionier_knz=?, auslager_knz=?
               WHERE id=?''',
            (z.get('platz', ''), z.get('artikel_nr', ''), z.get('bezeichnung', ''),
             z.get('nve', ''), z.get('menge', '0'), z.get('iso_einheit', 'STK'),
             z.get('zustand', '0 – verfügbar'), z.get('transport_knz', 'N'),
             z.get('kommissionier_knz', 'N'), z.get('auslager_knz', 'N'), z.get('id')),
        )


def loesche_bestand(bestand_id: int):
    with _verbindung() as conn:
        conn.execute('DELETE FROM bestand WHERE id=?', (bestand_id,))


# ---------------------------------------------------------------------------
# Personal
# ---------------------------------------------------------------------------
def lade_personal() -> list[dict]:
    with _verbindung() as conn:
        return [_als_dict(r) for r in conn.execute('SELECT * FROM personal ORDER BY personal_nr')]


def anlege_personal(z: dict):
    with _verbindung() as conn:
        conn.execute(
            'INSERT OR IGNORE INTO personal VALUES (?,?,?)',
            (z.get('personal_nr', ''), z.get('name', ''), z.get('funktionsprofil', '')),
        )


def aktualisiere_personal(z: dict):
    with _verbindung() as conn:
        conn.execute(
            'UPDATE personal SET name=?, funktionsprofil=? WHERE personal_nr=?',
            (z.get('name', ''), z.get('funktionsprofil', ''), z.get('personal_nr', '')),
        )


def loesche_personal(personal_nr: str):
    with _verbindung() as conn:
        conn.execute('DELETE FROM personal WHERE personal_nr=?', (personal_nr,))


# ---------------------------------------------------------------------------
# Funktionsprofil  (seiten als JSON gespeichert)
# ---------------------------------------------------------------------------
def lade_funktionsprofile() -> list[dict]:
    with _verbindung() as conn:
        result = []
        for row in conn.execute('SELECT * FROM funktionsprofil ORDER BY name'):
            d = _als_dict(row)
            seiten_raw = d.get('seiten', '[]')
            try:
                d['seiten'] = json.loads(seiten_raw)
            except (json.JSONDecodeError, TypeError):
                d['seiten'] = []
            result.append(d)
        return result


def anlege_funktionsprofil(z: dict):
    seiten = z.get('seiten', [])
    with _verbindung() as conn:
        conn.execute(
            'INSERT OR IGNORE INTO funktionsprofil VALUES (?,?,?)',
            (z.get('name', ''), z.get('beschreibung', ''),
             json.dumps(seiten, ensure_ascii=False)),
        )


def aktualisiere_funktionsprofil(z: dict):
    seiten = z.get('seiten', [])
    with _verbindung() as conn:
        conn.execute(
            'UPDATE funktionsprofil SET beschreibung=?, seiten=? WHERE name=?',
            (z.get('beschreibung', ''), json.dumps(seiten, ensure_ascii=False), z.get('name', '')),
        )


def loesche_funktionsprofil(name: str):
    with _verbindung() as conn:
        conn.execute('DELETE FROM funktionsprofil WHERE name=?', (name,))


# ---------------------------------------------------------------------------
# Wareneingang
# ---------------------------------------------------------------------------
def lade_wareneingang() -> list[dict]:
    with _verbindung() as conn:
        return [_als_dict(r) for r in conn.execute('SELECT * FROM wareneingang ORDER BY we_nr')]


def anlege_wareneingang(z: dict):
    _normalisiere_zahlen_in_zeile(z)
    with _verbindung() as conn:
        conn.execute(
            'INSERT OR IGNORE INTO wareneingang VALUES (?,?,?,?,?,?,?,?,?,?)',
            (z.get('we_nr', ''), z.get('lieferanten_nr', ''), z.get('lieferschein_nr', ''),
             z.get('artikel_nr', ''), z.get('artikelbezeichnung', ''),
             z.get('soll_menge', '0'), z.get('ist_menge', '0'),
             z.get('ladehilfsmittel', 'Palette'), z.get('zustand', '0 – verfügbar'),
             z.get('reservierter_platz', '')),
        )


def aktualisiere_wareneingang(z: dict):
    _normalisiere_zahlen_in_zeile(z)
    with _verbindung() as conn:
        conn.execute(
            '''UPDATE wareneingang SET lieferanten_nr=?, lieferschein_nr=?, artikel_nr=?,
               artikelbezeichnung=?, soll_menge=?, ist_menge=?, ladehilfsmittel=?,
               zustand=?, reservierter_platz=? WHERE we_nr=?''',
            (z.get('lieferanten_nr', ''), z.get('lieferschein_nr', ''), z.get('artikel_nr', ''),
             z.get('artikelbezeichnung', ''), z.get('soll_menge', '0'), z.get('ist_menge', '0'),
             z.get('ladehilfsmittel', 'Palette'), z.get('zustand', '0 – verfügbar'),
             z.get('reservierter_platz', ''), z.get('we_nr', '')),
        )


def loesche_wareneingang(we_nr: str):
    with _verbindung() as conn:
        conn.execute('DELETE FROM wareneingang WHERE we_nr=?', (we_nr,))


# ---------------------------------------------------------------------------
# Warenausgang
# ---------------------------------------------------------------------------
def lade_warenausgang() -> list[dict]:
    with _verbindung() as conn:
        return [_als_dict(r) for r in conn.execute('SELECT * FROM warenausgang ORDER BY wa_nr')]


def naechste_wa_nr() -> str:
    """Gibt die nächste freie Warenausgangsnummer zurück (Nummernkreis ab 20000000)."""
    with _verbindung() as conn:
        row = conn.execute('SELECT MAX(CAST(wa_nr AS INTEGER)) FROM warenausgang').fetchone()
        hoechste = row[0] or 0
    return str(max(int(hoechste), 19999999) + 1)


def anlege_warenausgang(z: dict):
    _normalisiere_zahlen_in_zeile(z)
    with _verbindung() as conn:
        conn.execute(
            'INSERT OR IGNORE INTO warenausgang VALUES (?,?,?,?,?,?,?,?,?,?)',
            (z.get('wa_nr', ''), z.get('kunden_nr', ''), z.get('referenz_nr', ''),
             z.get('artikel_nr', ''), z.get('artikelbezeichnung', ''),
             z.get('soll_menge', '0'), z.get('ist_menge', '0'),
             z.get('zustand', '0 – verfügbar'), z.get('reservierter_bestand_platz', ''),
             z.get('auslager_typ', '')),
        )


def aktualisiere_warenausgang(z: dict):
    _normalisiere_zahlen_in_zeile(z)
    with _verbindung() as conn:
        conn.execute(
            '''UPDATE warenausgang SET kunden_nr=?, referenz_nr=?, artikel_nr=?,
               artikelbezeichnung=?, soll_menge=?, ist_menge=?, zustand=?,
               reservierter_bestand_platz=?, auslager_typ=? WHERE wa_nr=?''',
            (z.get('kunden_nr', ''), z.get('referenz_nr', ''), z.get('artikel_nr', ''),
             z.get('artikelbezeichnung', ''), z.get('soll_menge', '0'), z.get('ist_menge', '0'),
             z.get('zustand', '0 – verfügbar'), z.get('reservierter_bestand_platz', ''),
             z.get('auslager_typ', ''), z.get('wa_nr', '')),
        )


def loesche_warenausgang(wa_nr: str):
    with _verbindung() as conn:
        conn.execute('DELETE FROM warenausgang WHERE wa_nr=?', (wa_nr,))


# ---------------------------------------------------------------------------
# Transporte
# ---------------------------------------------------------------------------
def lade_transporte() -> list[dict]:
    with _verbindung() as conn:
        return [_als_dict(r) for r in conn.execute('SELECT * FROM transporte ORDER BY transport_nr')]


def naechste_transport_nr() -> str:
    """Gibt die nächste freie Transportnummer im Format 00000001 zurück."""
    with _verbindung() as conn:
        row = conn.execute('SELECT MAX(CAST(transport_nr AS INTEGER)) FROM transporte').fetchone()
        hoechste = row[0] or 0
    return f'{int(hoechste) + 1:08d}'


def naechste_we_nr() -> str:
    """Gibt die nächste freie Wareneingangsnummer zurück (Nummernkreis ab 10000000)."""
    with _verbindung() as conn:
        row = conn.execute('SELECT MAX(CAST(we_nr AS INTEGER)) FROM wareneingang').fetchone()
        hoechste = row[0] or 0
    return str(max(int(hoechste), 9999999) + 1)


def anlege_transport(z: dict):
    _normalisiere_zahlen_in_zeile(z)
    with _verbindung() as conn:
        conn.execute(
            'INSERT OR IGNORE INTO transporte VALUES (?,?,?,?,?,?,?,?)',
            (z.get('transport_nr', ''), z.get('artikel_nr', ''), z.get('artikelbezeichnung', ''),
             z.get('zustand', '0 – verfügbar'), z.get('ist_menge', '0'),
             z.get('quellplatz', ''), z.get('zielplatz', ''), z.get('transporttyp', 'Nachschub')),
        )


def aktualisiere_transport(z: dict):
    _normalisiere_zahlen_in_zeile(z)
    with _verbindung() as conn:
        conn.execute(
            '''UPDATE transporte SET artikel_nr=?, artikelbezeichnung=?, zustand=?,
               ist_menge=?, quellplatz=?, zielplatz=?, transporttyp=? WHERE transport_nr=?''',
            (z.get('artikel_nr', ''), z.get('artikelbezeichnung', ''),
             z.get('zustand', '0 – verfügbar'), z.get('ist_menge', '0'),
             z.get('quellplatz', ''), z.get('zielplatz', ''), z.get('transporttyp', 'Nachschub'),
             z.get('transport_nr', '')),
        )


def loesche_transport(transport_nr: str):
    with _verbindung() as conn:
        conn.execute('DELETE FROM transporte WHERE transport_nr=?', (transport_nr,))


ALLE_SEITEN: dict[str, str] = {
    'dashboard': 'Dashboard',
    'stammdaten': 'Stammdaten',
    'artikel': 'Artikel',
    'lieferanten': 'Lieferanten',
    'kunden': 'Kunden',
    'lagerplatz': 'Lagerplatz',
    'bestand': 'Bestand',
    'wareneingang': 'Wareneingang',
    'einlagerungen': 'Einlagerungen',
    'warenausgang': 'Warenausgang',
    'auslagerung': 'Auslagerung',
    'transporte': 'Transporte',
    'nachschub': 'Nachschub',
    'umlagerungen': 'Umlagerungen',
    'einstellungen': 'Einstellungen',
    'personal': 'Personal',
    'funktionsprofil': 'Funktionsprofil',
    'batchjob': 'Batchjob',
}


def finde_artikel_nach_nummer(artikel_nr: str) -> dict | None:
    artikel_nr = str(artikel_nr or '').strip()
    if not artikel_nr:
        return None
    with _verbindung() as conn:
        row = conn.execute(
            'SELECT * FROM artikel WHERE artikel_nr=?',
            (artikel_nr,),
        ).fetchone()
    return _als_dict(row) if row else None


def hole_artikel_optionen() -> list[str]:
    return [
        str(z.get('artikel_nr', '')).strip()
        for z in lade_artikel()
        if str(z.get('artikel_nr', '')).strip()
    ]


def finde_personal_nach_nummer(personal_nr: str) -> dict | None:
    personal_nr = str(personal_nr or '').strip()
    if not personal_nr:
        return None
    with _verbindung() as conn:
        row = conn.execute(
            'SELECT * FROM personal WHERE personal_nr=?',
            (personal_nr,),
        ).fetchone()
    return _als_dict(row) if row else None


def hole_funktionsprofil_namen() -> list[str]:
    return [fp.get('name', '') for fp in lade_funktionsprofile() if fp.get('name')]


def finde_funktionsprofil(name: str) -> dict | None:
    name = str(name or '').strip()
    if not name:
        return None
    with _verbindung() as conn:
        row = conn.execute(
            'SELECT * FROM funktionsprofil WHERE name=?',
            (name,),
        ).fetchone()
    if not row:
        return None
    profil = _als_dict(row)
    seiten_raw = profil.get('seiten', '[]')
    try:
        profil['seiten'] = json.loads(seiten_raw)
    except (json.JSONDecodeError, TypeError):
        profil['seiten'] = []
    return profil


def hole_erlaubte_seiten(profil_name: str) -> set | None:
    if not profil_name:
        return None
    profil = finde_funktionsprofil(profil_name)
    if not profil:
        return set()
    seiten = profil.get('seiten', [])
    if seiten == '__alle__':
        return None
    return set(seiten)


def finde_freien_lagerplatz() -> dict | None:
    with _verbindung() as conn:
        row = conn.execute(
            '''SELECT * FROM lagerplatz
               WHERE belegt='Nein' AND transport_knz='N'
               ORDER BY platz
               LIMIT 1'''
        ).fetchone()
    return _als_dict(row) if row else None


def finde_lagerplatz_nach_platz(platz_key: str) -> dict | None:
    platz_key = str(platz_key or '').strip()
    if not platz_key:
        return None
    with _verbindung() as conn:
        row = conn.execute(
            'SELECT * FROM lagerplatz WHERE platz=?',
            (platz_key,),
        ).fetchone()
    return _als_dict(row) if row else None


def finde_wa_platz() -> dict | None:
    with _verbindung() as conn:
        row = conn.execute(
            "SELECT * FROM lagerplatz WHERE platztyp='WA' ORDER BY platz LIMIT 1"
        ).fetchone()
    return _als_dict(row) if row else None


def finde_bestand_fuer_artikel(artikel_nr: str) -> dict | None:
    artikel_nr = str(artikel_nr or '').strip()
    if not artikel_nr:
        return None
    with _verbindung() as conn:
        row = conn.execute(
            '''SELECT * FROM bestand
               WHERE artikel_nr=? AND zustand LIKE '0%'
                 AND auslager_knz='N' AND kommissionier_knz='N'
               ORDER BY platz
               LIMIT 1''',
            (artikel_nr,),
        ).fetchone()
    return _als_dict(row) if row else None


def hole_bestand_fuer_artikel_transport(artikel_nr: str) -> list[dict]:
    """Alle Bestandseinträge für einen Artikel, die noch nicht für Transport reserviert sind."""
    artikel_nr = str(artikel_nr or '').strip()
    if not artikel_nr:
        return []
    with _verbindung() as conn:
        rows = conn.execute(
            '''SELECT * FROM bestand
               WHERE artikel_nr=? AND transport_knz='N'
               ORDER BY platz''',
            (artikel_nr,),
        ).fetchall()
    return [_als_dict(r) for r in rows]


def hole_freie_lagerplaetze() -> list[dict]:
    """Alle Lagerplätze, die nicht belegt und nicht für einen Transport reserviert sind."""
    with _verbindung() as conn:
        rows = conn.execute(
            "SELECT * FROM lagerplatz WHERE belegt='Nein' AND transport_knz='N' ORDER BY platz"
        ).fetchall()
    return [_als_dict(r) for r in rows]


def hole_bestand_auf_k_plaetzen(artikel_nr: str) -> list[dict]:
    """Bestandseinträge für diesen Artikel auf K-Plätzen (Kommissionierplatz)."""
    artikel_nr = str(artikel_nr or '').strip()
    if not artikel_nr:
        return []
    with _verbindung() as conn:
        rows = conn.execute(
            '''SELECT b.* FROM bestand b
               JOIN lagerplatz l ON b.platz = l.platz
               WHERE b.artikel_nr=? AND l.platztyp='K'
               ORDER BY b.platz''',
            (artikel_nr,),
        ).fetchall()
    return [_als_dict(r) for r in rows]


def hole_bestand_auf_r_plaetzen_frei(artikel_nr: str) -> list[dict]:
    """Bestandseinträge für diesen Artikel auf R-Plätzen, noch nicht für Transport reserviert."""
    artikel_nr = str(artikel_nr or '').strip()
    if not artikel_nr:
        return []
    with _verbindung() as conn:
        rows = conn.execute(
            '''SELECT b.* FROM bestand b
               JOIN lagerplatz l ON b.platz = l.platz
               WHERE b.artikel_nr=? AND l.platztyp='R' AND b.transport_knz='N'
               ORDER BY b.platz''',
            (artikel_nr,),
        ).fetchall()
    return [_als_dict(r) for r in rows]


def hole_freien_k_platz() -> dict | None:
    """Erster freier K-Platz (belegt='Nein', transport_knz='N')."""
    with _verbindung() as conn:
        row = conn.execute(
            '''SELECT * FROM lagerplatz
               WHERE platztyp='K' AND belegt='Nein' AND transport_knz='N'
               ORDER BY platz
               LIMIT 1'''
        ).fetchone()
    return _als_dict(row) if row else None


def hole_lagermenge_je_artikel() -> dict[str, float]:
    """Gibt die kumulierte Lagermenge (SUM menge) je artikel_nr aus der Bestandstabelle zurück."""
    with _verbindung() as conn:
        rows = conn.execute(
            'SELECT artikel_nr, SUM(CAST(menge AS REAL)) FROM bestand GROUP BY artikel_nr'
        ).fetchall()
    return {row[0]: row[1] or 0.0 for row in rows}


def finde_bestandseintrag(platz_key: str, artikel_nr: str) -> dict | None:
    platz_key = str(platz_key or '').strip()
    artikel_nr = str(artikel_nr or '').strip()
    if not platz_key or not artikel_nr:
        return None
    with _verbindung() as conn:
        row = conn.execute(
            'SELECT * FROM bestand WHERE platz=? AND artikel_nr=? ORDER BY id LIMIT 1',
            (platz_key, artikel_nr),
        ).fetchone()
    return _als_dict(row) if row else None

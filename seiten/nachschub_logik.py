import datenbank as db


def fuehre_nachschub_durch() -> tuple[int, list[str]]:
    """
    Überprüft alle Artikel auf Nachschubbedarf am K-Platz.
    Erstellt automatisch Nachschub-Transporte (R-Platz → K-Platz).
    Gibt (Anzahl erstellter Transporte, Protokoll-Zeilen) zurück.
    """
    erstellt  = 0
    protokoll: list[str] = []

    for artikel in db.lade_artikel():
        artikel_nr  = artikel.get('artikel_nr', '')
        bezeichnung = artikel.get('bezeichnung', '')

        try:
            min_k = int(float(str(artikel.get('min_menge_pal_kplatz', '0') or '0')))
        except (ValueError, TypeError):
            min_k = 0

        if min_k <= 0:
            continue

        # Aktuelle Anzahl Bestandseinträge (Paletten) auf K-Plätzen
        k_bestand = db.hole_bestand_auf_k_plaetzen(artikel_nr)
        k_ist      = len(k_bestand)

        if k_ist >= min_k:
            protokoll.append(f'✓  {artikel_nr} {bezeichnung}: K-Platz {k_ist}/{min_k} – OK')
            continue

        bedarf = min_k - k_ist
        protokoll.append(
            f'⚡ {artikel_nr} {bezeichnung}: K-Platz {k_ist}/{min_k} → {bedarf} Nachschub nötig'
        )

        # R-Platz-Bestände holen (noch nicht für Transport reserviert)
        r_liste = db.hole_bestand_auf_r_plaetzen_frei(artikel_nr)
        if not r_liste:
            protokoll.append('   → Kein freier R-Platz-Bestand vorhanden, übersprungen.')
            continue

        for i in range(min(bedarf, len(r_liste))):
            r_bestand = r_liste[i]

            # Freien K-Platz als Ziel suchen
            ziel_lp = db.hole_freien_k_platz()
            if not ziel_lp:
                protokoll.append('   → Kein freier K-Platz verfügbar.')
                break

            transport_nr = db.naechste_transport_nr()
            neue_zeile = {
                'transport_nr':       transport_nr,
                'transporttyp':       'Nachschub',
                'artikel_nr':         artikel_nr,
                'artikelbezeichnung': bezeichnung,
                'zustand':            '1 – Strategiert',
                'ist_menge':          r_bestand.get('menge', '0'),
                'quellplatz':         r_bestand.get('platz', ''),
                'zielplatz':          ziel_lp.get('platz', ''),
            }

            # KNZ setzen: Quellbestand + Zielplatz reservieren
            r_bestand['transport_knz'] = 'J'
            db.aktualisiere_bestand(r_bestand)
            ziel_lp['transport_knz'] = 'J'
            db.aktualisiere_lagerplatz(ziel_lp)
            db.anlege_transport(neue_zeile)

            protokoll.append(
                f'   → Transport {transport_nr}: {r_bestand["platz"]} → {ziel_lp["platz"]}'
            )
            erstellt += 1

    if not protokoll:
        protokoll.append('Keine Artikel mit Nachschubbedarf konfiguriert (min_menge_pal_kplatz = 0).')

    return erstellt, protokoll

from nicegui import ui


def speichere_csv_vorlage(kopfzeile: str, dateiname: str) -> None:
    inhalt = '\ufeff' + kopfzeile + '\n'
    ui.download.content(inhalt, dateiname, media_type='text/csv')
    ui.notify(f'Vorlage wird heruntergeladen: {dateiname}', type='positive')

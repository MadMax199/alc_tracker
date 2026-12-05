# Alc Tracker

Django-Webapp zum individuellen Erfassen und Anzeigen von Alkoholkonsum.

## Lokale Entwicklung

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py migrate --database=dashboard
python manage.py runserver
```

Die App ist anschliessend unter <http://127.0.0.1:8000/> erreichbar.

Nach dem Start kannst du unter <http://127.0.0.1:8000/accounts/signup/> ein Konto
anlegen und dich anmelden. Die App speichert Konsumeintraege nutzerbezogen.

## Forschungsdashboard

Forschende mit einer administrativ zugewiesenen Django-Gruppe `researchers`
(oder Superuser) koennen `/research/` aufrufen. Das Dashboard vergleicht
Tages-, Wochen-, Monats- und Jahreswerte je Person; ESA-Daten werden nicht
verwendet.

Die Forschungswerte liegen in einer separaten SQLite-Datei `dashboard.sqlite3`.
Die Datei enthaelt Klarname und aggregierte Reinalkoholwerte je Person und Tag.
Eintraege werden nur nach ausdruecklicher Einwilligung in der persoenlichen
Uebersicht uebernommen. Dort kann die Einwilligung widerrufen werden; der
zugehoerige Forschungsdatensatz wird dabei geloescht. Ohne Einwilligung werden
keine Daten in die Forschungsdatenbank kopiert. Die Mitglieder der Gruppe
`researchers` werden ueber die Django-Administration verwaltet.
Das Dashboard stellt die Daten mit responsiven Balkendiagrammen und
Kohortenmittelwerten/-medianen dar.

Zum lokalen Testen kann ein Superuser mit `python manage.py createsuperuser`
angelegt werden. Superuser koennen das Forschungsdashboard direkt unter
`/research/` aufrufen. Normale Teilnehmende muessen in ihrer Uebersicht
ausdruecklich einwilligen; ohne Einwilligung erscheinen sie nicht im Vergleich.

Die Einwilligung und der Zugriffsschutz sind technische Vorkehrungen und
ersetzen keine Pruefung der fuer eine reale Studie erforderlichen
Datenschutzinformation, Aufbewahrungsfristen und Forschungsfreigaben.

## BLS-Referenzdaten importieren

Die XLSX-Datei `BLS_4_0_Daten_2025_DE.xlsx` wird ueber die Management-Command
`python manage.py import_bls` importiert. Optional kann ein anderer Dateipfad
angegeben werden: `python manage.py import_bls <datei.xlsx>`.

Importiert werden ausschliesslich Eintraege mit BLS-Code-Praefix `P` und einem
numerischen Wert groesser als `0.5` in `ALC Alkohol (Ethanol) [g/100g]`.
Nichtnumerische Werte wie `<LOD`, `<LOQ` und `-` werden als fehlend behandelt,
nicht als Null. Eintraege bei oder unter dem Grenzwert sowie fehlende Werte
werden nicht in die Referenzliste uebernommen. Der Grenzwert ist hier eine
Katalog-Auswahlregel, keine Umrechnung von g/100g in Vol.-% und keine
Alkoholfrei-Klassifikation. Herkunft und Literaturreferenz aus den
entsprechenden ALC-Spalten werden mitimportiert. Bei den 119 P-Eintraegen der beigefuegten Datei
liegen 112 ueber 0.5; vier positive Werte bei oder unter 0.5 werden damit
ausgeschlossen.

Die BLS-Werte bleiben Referenzinformationen in g/100g. Fuer den
Konsum-Reinalkohol muss die Person die Getraenkemenge in ml und den
Alkoholgehalt in Vol.-% angeben. Berechnet wird:

`Reinalkohol (g) = Menge (ml) × Vol.-% / 100 × 0.789 g/ml`

Die Dichte 0.789 g/ml wird ungerundet verwendet; das Ergebnis wird auf drei
Nachkommastellen gespeichert.

## API

Die API setzt Authentifizierung voraus. Nutzerbezogene Eintraege sind nur fuer
den angemeldeten Nutzer sichtbar.

- `POST /api-token-auth/` mit `username` und `password` gibt ein API-Token zurueck.
- `GET /api/v1/beverages/` listet die BLS-Referenzen.
- `GET` und `POST /api/v1/consumptions/` listen bzw. erfassen Eintraege.
- `GET`, `PUT`, `PATCH` und `DELETE /api/v1/consumptions/<id>/` verwalten eigene
  Eintraege.

Ein Konsumeintrag benoetigt `beverage`, `volume_ml` und `abv_percent`.
`consumed_at` ist optional. `pure_alcohol_g` wird serverseitig berechnet.

Die enthaltene Konfiguration ist fuer lokale Entwicklung gedacht. Vor einem
produktiven Einsatz muessen insbesondere `DJANGO_SECRET_KEY`, HTTPS, erlaubte
Hosts und Datenschutz-/Zugriffseinstellungen passend konfiguriert werden.

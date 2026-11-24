# Alc Tracker

Django-Grundgeruest fuer eine Webapp zur Erfassung des individuellen Alkoholkonsums.

## Lokale Entwicklung

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Die App ist anschliessend unter <http://127.0.0.1:8000/> erreichbar.

Die enthaltene Django-Konfiguration ist fuer die lokale Entwicklung gedacht und
muss vor einem produktiven Einsatz angepasst werden.

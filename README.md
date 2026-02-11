# XML Validator API

FastAPI aplikacja do walidacji plików XML względem wielu schematów XSD.

## Kluczowe cechy

✅ **Zbiera WSZYSTKIE błędy walidacji** - nie zatrzymuje się na pierwszym błędzie  
✅ **Walidacja względem wielu XSD** - sprawdza plik XML względem wszystkich schematów w katalogu  
✅ **REST API** - łatwa integracja przez HTTP  
✅ **Szczegółowe raporty JSON** - numery linii, kolumn, opisy błędów  
✅ **Rozróżnienie błędów** - well-formedness vs schema validation  

## Instalacja

```bash
# Zainstaluj zależności
pip install -r requirements.txt

# 1. Stwórz .venv w katalogu projektu
python -m venv .venv

# 2. Aktywuj (wtedy Python automatycznie używa .venv)
source .venv/bin/activate

# 3. Instaluj (pakiety trafią do .venv)
pip install -r requirements.txt

# 4. Uruchom
python main.py

# Żeby dezaktywować
deactivate
```

## Uruchomienie

```bash
# Uruchom serwer
python main.py

# Lub z uvicorn bezpośrednio
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

Serwer będzie dostępny pod adresem: `http://localhost:8000`

## Struktura projektu

```
.
├── main.py                    # Główna aplikacja FastAPI
├── requirements.txt           # Zależności Python
├── xsd_schemas/              # Katalog ze schematami XSD
│   ├── example_catalog.xsd   # Przykładowy XSD 1
│   └── strict_validation.xsd # Przykładowy XSD 2
└── test_data/                # Przykładowe pliki XML do testów
    ├── valid_catalog.xml     # Poprawny XML
    ├── invalid_catalog.xml   # XML z błędami walidacji
    └── malformed.xml         # Źle sformatowany XML
```

## Użycie API

### 1. Sprawdź dostępne endpointy

```bash
curl http://localhost:8000/
```

### 2. Zobacz załadowane schematy XSD

```bash
curl http://localhost:8000/schemas
```

Odpowiedź:
```json
{
  "total_schemas": 2,
  "schemas": ["example_catalog.xsd", "strict_validation.xsd"],
  "xsd_directory": "./xsd_schemas"
}
```

### 3. Waliduj plik XML

```bash
curl -X POST http://localhost:8000/validate \
  -F "file=@test_data/invalid_catalog.xml"
```

Odpowiedź dla pliku z błędami:
```json
{
  "is_valid": false,
  "xml_filename": "invalid_catalog.xml",
  "total_errors": 12,
  "errors": [
    {
      "line": 7,
      "column": 0,
      "message": "Element 'year': 2500 is not a valid value of the atomic type 'yearType'.",
      "schema_file": "strict_validation.xsd",
      "error_type": "schema"
    },
    {
      "line": 8,
      "column": 0,
      "message": "Element 'price': '-10.00' is not a valid value of the atomic type 'priceType'.",
      "schema_file": "strict_validation.xsd",
      "error_type": "schema"
    },
    // ... więcej błędów
  ],
  "schemas_checked": ["example_catalog.xsd", "strict_validation.xsd"]
}
```

Odpowiedź dla poprawnego pliku:
```json
{
  "is_valid": true,
  "xml_filename": "valid_catalog.xml",
  "total_errors": 0,
  "errors": [],
  "schemas_checked": ["example_catalog.xsd", "strict_validation.xsd"]
}
```

### 4. Health check

```bash
curl http://localhost:8000/health
```

## Testowanie

### Test z cURL

```bash
# Test poprawnego XML
curl -X POST http://localhost:8000/validate \
  -F "file=@test_data/valid_catalog.xml"

# Test XML z błędami walidacji
curl -X POST http://localhost:8000/validate \
  -F "file=@test_data/invalid_catalog.xml"

# Test źle sformatowanego XML
curl -X POST http://localhost:8000/validate \
  -F "file=@test_data/malformed.xml"
```

### Test z Python

```python
import requests

# Upload pliku
with open('test_data/invalid_catalog.xml', 'rb') as f:
    response = requests.post(
        'http://localhost:8000/validate',
        files={'file': f}
    )

report = response.json()
print(f"Plik: {report['xml_filename']}")
print(f"Poprawny: {report['is_valid']}")
print(f"Liczba błędów: {report['total_errors']}")

for error in report['errors']:
    print(f"  Linia {error['line']}: {error['message']}")
```

## Dodawanie własnych schematów XSD

1. Umieść pliki `.xsd` w katalogu `xsd_schemas/`
2. Restart serwera
3. Nowe schematy zostaną automatycznie załadowane

## Interaktywna dokumentacja API

Po uruchomieniu serwera dostępne są:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## Jak to działa?

1. **Upload**: Klient wysyła plik XML przez POST na `/validate`
2. **Well-formedness**: Najpierw sprawdzamy czy XML jest poprawnie sformatowany
3. **Schema validation**: Walidujemy względem WSZYSTKICH schematów XSD
4. **Error collection**: Zbieramy WSZYSTKIE błędy (nie zatrzymujemy się na pierwszym)
5. **Report**: Zwracamy kompletny raport JSON z wszystkimi błędami

## Technologie

- **FastAPI** - nowoczesny framework web
- **lxml** - wydajna biblioteka XML/XSD z obsługą error logs
- **Pydantic** - walidacja modeli danych
- **Uvicorn** - ASGI server

## Rozszerzenia (opcjonalne)

Możesz łatwo dodać:

- Upload wielu plików XML naraz
- Wybór konkretnych schematów do walidacji
- Export raportu do PDF/HTML
- Webhook notifications
- Przechowywanie historii walidacji
- Autoryzację API (API keys)
- Rate limiting
- Docker container

## Licencja

MIT

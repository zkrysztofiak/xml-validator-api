# 🚀 Quick Start - XML Validator API

## Szybkie uruchomienie (3 kroki)

### 1️⃣ Zainstaluj zależności
```bash
pip install -r requirements.txt
```

### 2️⃣ Uruchom serwer
```bash
python main.py
```

Serwer będzie dostępny na: **http://localhost:8000**

### 3️⃣ Testuj!
```bash
# W nowym terminalu
python test_api.py
```

## 📝 Szybki test z curl

```bash
# Test poprawnego pliku
curl -X POST http://localhost:8000/validate \
  -F "file=@test_data/valid_catalog.xml"

# Test pliku z błędami
curl -X POST http://localhost:8000/validate \
  -F "file=@test_data/invalid_catalog.xml"
```

## 📚 Dokumentacja API (interaktywna)

Otwórz w przeglądarce:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## 🐳 Alternatywnie: Docker

```bash
# Build i uruchom
docker-compose up --build

# Lub tylko Docker
docker build -t xml-validator .
docker run -p 8000:8000 xml-validator
```

## ✏️ Dodaj swoje schematy XSD

1. Umieść pliki `.xsd` w katalogu `xsd_schemas/`
2. Restart serwera
3. Gotowe! Nowe schematy są automatycznie załadowane

## 📊 Przykładowy wynik (JSON)

```json
{
  "is_valid": false,
  "xml_filename": "invalid_catalog.xml",
  "total_errors": 8,
  "errors": [
    {
      "line": 7,
      "column": 0,
      "message": "Element 'year': 2500 is not a valid value...",
      "schema_file": "strict_validation.xsd",
      "error_type": "schema"
    }
  ],
  "schemas_checked": ["example_catalog.xsd", "strict_validation.xsd"]
}
```

## ❓ Pytania?

Zajrzyj do **README.md** dla pełnej dokumentacji!

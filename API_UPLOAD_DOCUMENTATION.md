# Multipart File Upload Endpoint Documentation

## Überblick

Der neue `/tag-upload` Endpoint ermöglicht es, Bilder direkt als Multipart Form Data hochzuladen und zu verarbeiten, ohne dass die Datei zuvor auf dem Server vorhanden sein muss.

## Endpoint Details

### POST `/tag-upload`

Taggt ein hochgeladenes Bild mit allen konfigurierbaren Parametern.

#### Request Parameter (Multipart Form Data)

| Parameter | Typ | Erforderlich | Standard | Beschreibung |
|-----------|-----|--------------|----------|--------------|
| `file` | File | ✓ | - | Bilddatei zum hochladen (jpg, jpeg, png, gif, webp, bmp, tiff) |
| `general_thresh` | Float | | 0.35 | Schwellenwert für allgemeine Tags (0.0-1.0) |
| `character_thresh` | Float | | 0.85 | Schwellenwert für Charakter-Tags (0.0-1.0) |
| `hide_rating_tags` | Boolean | | false | Rating-Tags ausblenden (true/false) |
| `character_tags_first` | Boolean | | false | Charakter-Tags an erster Stelle platzieren (true/false) |
| `remove_separator` | Boolean | | false | Unterstrich-Trennzeichen in Tags entfernen (true/false) |
| `hierarchical_prefix` | String | | "wd" | Präfix für hierarchische XMP-Tags (z.B. "wd", "ram", "st") |
| `save_xmp` | Boolean | | false | Tags in XMP-Sidecar-Datei speichern (true/false) |

#### Response

```json
{
  "status": "success",
  "message": "Successfully tagged image with 42 tags",
  "model": "wd-vit-tagger-v3",
  "tags": [
    "1girl",
    "artist_name",
    "blue_hair",
    ...
  ],
  "tags_hierarchical": {
    "general": ["1girl", "artist_name", "blue_hair", ...],
    "character": ["anime_character_name", ...],
    "rating": ["safe", ...]
  }
}
```

#### Mögliche Status-Codes

- **200 OK**: Erfolgreich verarbeitet
- **400 Bad Request**: Ungültige Datei oder Parameter
- **404 Not Found**: Modell nicht gefunden
- **503 Service Unavailable**: Modell nicht geladen
- **500 Internal Server Error**: Verarbeitungsfehler

## Verwendungsbeispiele

### cURL

```bash
curl -X POST "http://localhost:8765/tag-upload" \
  -F "file=@/path/to/image.jpg" \
  -F "general_thresh=0.35" \
  -F "character_thresh=0.85" \
  -F "hide_rating_tags=false" \
  -F "remove_separator=true"
```

### Python (requests)

```python
import requests

url = "http://localhost:8765/tag-upload"
files = {"file": open("image.jpg", "rb")}
data = {
    "general_thresh": 0.35,
    "character_thresh": 0.85,
    "hide_rating_tags": False,
    "remove_separator": True,
    "save_xmp": False
}

response = requests.post(url, files=files, data=data)
result = response.json()

print(f"Status: {result['status']}")
print(f"Tags: {', '.join(result['tags'])}")
```

### JavaScript (Fetch API)

```javascript
const fileInput = document.getElementById("imageFile");
const formData = new FormData();

formData.append("file", fileInput.files[0]);
formData.append("general_thresh", 0.35);
formData.append("character_thresh", 0.85);
formData.append("hide_rating_tags", false);
formData.append("remove_separator", true);

const response = await fetch("http://localhost:8765/tag-upload", {
  method: "POST",
  body: formData
});

const result = await response.json();
console.log("Tags:", result.tags);
```

## Postman Import

1. Öffnen Sie Postman
2. Klicken Sie auf "Import" (oben links)
3. Wählen Sie "File" und laden Sie die `Postman_Collection.json` Datei
4. Die Collection wird mit allen vordefinierten Requests importiert
5. Verwenden Sie den "Tag Image (Multipart Upload)" Request
6. Klicken Sie bei "file" auf "Select File" und wählen Sie Ihr Bild

### Postman Quick Start (Multipart Upload)

1. **Methode**: POST
2. **URL**: `http://localhost:8765/tag-upload`
3. **Body Tab**: Wählen Sie "form-data"
4. **Parameter hinzufügen**:
   - `file` (Typ: File) - Ihre Bilddatei
   - `general_thresh` (Typ: Text) - `0.35`
   - `character_thresh` (Typ: Text) - `0.85`
   - `hide_rating_tags` (Typ: Text) - `false`
   - `remove_separator` (Typ: Text) - `true` (optional)

5. Klicken Sie "Send"

## Vergleich der Endpoints

| Endpoint | Input | Szenario | Vorteile |
|----------|-------|----------|----------|
| `/tag` | Dateipfad (JSON) | Lokale Dateien auf dem Server | Schnell, keine Upload-Overhead |
| `/tag-upload` | Datei-Upload (Multipart) | Dateien vom Client | Flexibel, kein Serverzugriff erforderlich |
| `/tag-batch` | Verzeichnispfad (JSON) | Mehrere Dateien auf dem Server | Batch-Verarbeitung |

## Sicherheitshinweise

1. **Dateityp-Validierung**: Nur unterstützte Bildformate werden akzeptiert
2. **Temporäre Dateien**: Hochgeladene Dateien werden nach der Verarbeitung gelöscht
3. **Größenbeschränkung**: Zu kleine Dateien (< 1KB) werden abgelehnt
4. **Server-Port**: Stellen Sie sicher, dass der Server auf dem richtigen Port läuft (Standard: 8765)

## Neue Abhängigkeiten

Das FastAPI Framework unterstützt Multipart-Uploads nativ, daher sind keine zusätzlichen Abhängigkeiten erforderlich.

Bestehende Anforderungen:
- `fastapi>=0.104.0` (für `UploadFile` und `File`)
- `python-multipart>=0.0.6` (wird von FastAPI empfohlen für Multipart-Parsing)

## Fehlerbehandlung

### Zu kleine Datei
```json
{
  "status": "skipped",
  "message": "File size too small (512 bytes)",
  "tags": [],
  "tags_hierarchical": {"general": [], "character": [], "rating": []}
}
```

### Nicht unterstütztes Dateiformat
```json
{
  "detail": "File type not supported. Allowed: .jpg, .jpeg, .png, .gif, .webp, .bmp, .tiff"
}
```

### Modell nicht geladen
```json
{
  "detail": "WD-v3 model not loaded"
}
```

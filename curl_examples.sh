#!/bin/bash
# AI Image Auto Tagger - cURL Request Examples
# Diese Datei enthält Beispiele für alle API-Endpoints mit cURL

# ==============================================================================
# 1. HEALTH CHECK
# ==============================================================================
# Überprüfe, ob der Server läuft und welche Modelle geladen sind
echo "=== Health Check ==="
curl -X GET "http://localhost:8765/"
echo ""

# ==============================================================================
# 2. TAG IMAGE FROM FILE PATH (JSON Request)
# ==============================================================================
# Tagge ein Bild vom Dateisystem basierend auf dem Pfad
echo "=== Tag Image from File Path ==="
curl -X POST "http://localhost:8765/tag" \
  -H "Content-Type: application/json" \
  -d '{
    "image_path": "C:/Users/YourUser/Pictures/example.jpg",
    "general_thresh": 0.35,
    "character_thresh": 0.85,
    "hide_rating_tags": false,
    "character_tags_first": false,
    "remove_separator": false,
    "hierarchical_prefix": "wd",
    "save_xmp": false,
    "overwrite_tags": false
  }'
echo ""

# ==============================================================================
# 3. TAG IMAGE FROM FILE UPLOAD (MULTIPART - NEUE FUNKTION!)
# ==============================================================================
# Lade ein Bild hoch und tagge es mit allen Parametern
echo "=== Tag Image from File Upload (Multipart) ==="
# Beispiel mit Standardeinstellungen
curl -X POST "http://localhost:8765/tag-upload" \
  -F "file=@/path/to/your/image.jpg" \
  -F "general_thresh=0.35" \
  -F "character_thresh=0.85" \
  -F "hide_rating_tags=false" \
  -F "character_tags_first=false" \
  -F "remove_separator=false" \
  -F "hierarchical_prefix=wd" \
  -F "save_xmp=false"
echo ""

# Beispiel 2: Mit Separator-Entfernung und XMP-Speicherung
echo "=== Tag Image - Advanced (with XMP save and separator removal) ==="
curl -X POST "http://localhost:8765/tag-upload" \
  -F "file=@/path/to/your/image.jpg" \
  -F "general_thresh=0.30" \
  -F "character_thresh=0.80" \
  -F "hide_rating_tags=true" \
  -F "character_tags_first=true" \
  -F "remove_separator=true" \
  -F "hierarchical_prefix=wd" \
  -F "save_xmp=true"
echo ""

# Beispiel 3: Mit benutzerdefinierten Schwellenwerten
echo "=== Tag Image - Custom Thresholds ==="
curl -X POST "http://localhost:8765/tag-upload" \
  -F "file=@/path/to/your/image.jpg" \
  -F "general_thresh=0.50" \
  -F "character_thresh=0.90" \
  -F "hide_rating_tags=false" \
  -F "remove_separator=false" \
  -F "hierarchical_prefix=custom_prefix" \
  -F "save_xmp=false"
echo ""

# ==============================================================================
# 4. TAG BATCH - PROCESS DIRECTORY
# ==============================================================================
# Tagge alle Bilder in einem Verzeichnis rekursiv
echo "=== Tag Batch (Directory) ==="
curl -X POST "http://localhost:8765/tag-batch" \
  -H "Content-Type: application/json" \
  -d '{
    "image_path": "C:/Users/YourUser/Pictures",
    "general_thresh": 0.35,
    "character_thresh": 0.85,
    "hide_rating_tags": false,
    "character_tags_first": false,
    "remove_separator": false,
    "hierarchical_prefix": "wd",
    "save_xmp": true,
    "overwrite_tags": false
  }'
echo ""

# ==============================================================================
# PARAMETER-ERKLÄRUNG
# ==============================================================================
# 
# general_thresh (0.0-1.0):
#   - Schwellenwert für allgemeine Tags
#   - Niedrigere Werte = mehr Tags erkannt
#   - Beispiel: 0.35 ist Standard, 0.5 = restriktiver
#
# character_thresh (0.0-1.0):
#   - Schwellenwert für Charakter-Erkennungen
#   - Normalerweise höher als general_thresh
#   - Beispiel: 0.85 ist Standard
#
# hide_rating_tags (true/false):
#   - Wenn true: "safe", "questionable", "explicit" werden nicht zurückgegeben
#
# character_tags_first (true/false):
#   - Wenn true: Charakter-Tags stehen am Anfang der Tagliste
#   - Wenn false: Reihenfolge nach Konfidenz
#
# remove_separator (true/false):
#   - Wenn true: Unterstriche in Tags werden entfernt (z.B. "blue_hair" -> "blue hair")
#   - Wenn false: Original-Tag-Format bleibt erhalten
#
# hierarchical_prefix (string):
#   - Präfix für hierarchische XMP-Tags
#   - Beispiele: "wd", "ram", "st", "custom"
#   - Wird nur verwendet wenn save_xmp=true
#
# save_xmp (true/false):
#   - Wenn true: Tags werden in XMP-Sidecar-Datei gespeichert
#   - Wenn false: Nur JSON-Response, keine Datei-Änderungen
#
# ==============================================================================
# WINDOWS BATCH FILE EQUIVALENT
# ==============================================================================
#
# Für Windows PowerShell oder CMD nutzen Sie folgende Syntax:
#
# PowerShell:
# $form = @{
#     file = Get-Item 'C:\path\to\image.jpg'
#     general_thresh = '0.35'
#     character_thresh = '0.85'
# }
# Invoke-WebRequest -Uri "http://localhost:8765/tag-upload" -Form $form -Method Post
#
# CMD mit curl (falls installiert):
# curl -X POST "http://localhost:8765/tag-upload" ^
#   -F "file=@C:\path\to\image.jpg" ^
#   -F "general_thresh=0.35" ^
#   -F "character_thresh=0.85"
#
# ==============================================================================

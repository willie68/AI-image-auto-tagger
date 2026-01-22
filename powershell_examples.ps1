# AI Image Auto Tagger - PowerShell Request Examples
# Diese Datei enthält Beispiele für alle API-Endpoints mit PowerShell

# ==============================================================================
# 1. HEALTH CHECK
# ==============================================================================
# Überprüfe, ob der Server läuft und welche Modelle geladen sind
Write-Host "=== Health Check ===" -ForegroundColor Cyan
$response = Invoke-RestMethod -Uri "http://localhost:8765/" -Method Get
$response | ConvertTo-Json | Write-Host
Write-Host ""

# ==============================================================================
# 2. TAG IMAGE FROM FILE PATH (JSON Request)
# ==============================================================================
# Tagge ein Bild vom Dateisystem basierend auf dem Pfad
Write-Host "=== Tag Image from File Path ===" -ForegroundColor Cyan
$body = @{
    image_path = "C:\Users\YourUser\Pictures\example.jpg"
    general_thresh = 0.35
    character_thresh = 0.85
    hide_rating_tags = $false
    character_tags_first = $false
    remove_separator = $false
    hierarchical_prefix = "wd"
    save_xmp = $false
    overwrite_tags = $false
} | ConvertTo-Json

$response = Invoke-RestMethod -Uri "http://localhost:8765/tag" `
    -Method Post `
    -ContentType "application/json" `
    -Body $body

$response | ConvertTo-Json | Write-Host
Write-Host ""

# ==============================================================================
# 3. TAG IMAGE FROM FILE UPLOAD (MULTIPART - NEUE FUNKTION!)
# ==============================================================================
# Lade ein Bild hoch und tagge es mit Standardeinstellungen

Write-Host "=== Tag Image from File Upload (Multipart) - Standard ===" -ForegroundColor Cyan

# Pfad zur Bilddatei (anpassen!)
$imagePath = "C:\Users\YourUser\Pictures\example.jpg"

# FormData vorbereiten
$form = @{
    file = Get-Item -Path $imagePath
    general_thresh = "0.35"
    character_thresh = "0.85"
    hide_rating_tags = "false"
    character_tags_first = "false"
    remove_separator = "false"
    hierarchical_prefix = "wd"
    save_xmp = "false"
}

$response = Invoke-WebRequest -Uri "http://localhost:8765/tag-upload" `
    -Method Post `
    -Form $form

$result = $response.Content | ConvertFrom-Json
$result | ConvertTo-Json | Write-Host
Write-Host ""

# ==============================================================================
# ADVANCED EXAMPLE: Tag Image mit XMP-Speicherung und Separator-Entfernung
# ==============================================================================

Write-Host "=== Tag Image - Advanced (with XMP save and separator removal) ===" -ForegroundColor Cyan

$form = @{
    file = Get-Item -Path $imagePath
    general_thresh = "0.30"
    character_thresh = "0.80"
    hide_rating_tags = "true"
    character_tags_first = "true"
    remove_separator = "true"
    hierarchical_prefix = "wd"
    save_xmp = "true"
}

$response = Invoke-WebRequest -Uri "http://localhost:8765/tag-upload" `
    -Method Post `
    -Form $form

$result = $response.Content | ConvertFrom-Json
Write-Host "Status: $($result.status)" -ForegroundColor Green
Write-Host "Message: $($result.message)"
Write-Host "Tags found: $($result.tags.Count)"
Write-Host "First 10 tags: $($result.tags | Select-Object -First 10 | ConvertTo-Json)"
Write-Host ""

# ==============================================================================
# CUSTOM EXAMPLE: Benutzerdefinierte Schwellenwerte
# ==============================================================================

Write-Host "=== Tag Image - Custom Thresholds ===" -ForegroundColor Cyan

$form = @{
    file = Get-Item -Path $imagePath
    general_thresh = "0.50"
    character_thresh = "0.90"
    hide_rating_tags = "false"
    remove_separator = "false"
    hierarchical_prefix = "custom_prefix"
    save_xmp = "false"
}

$response = Invoke-WebRequest -Uri "http://localhost:8765/tag-upload" `
    -Method Post `
    -Form $form

$result = $response.Content | ConvertFrom-Json
$result | ConvertTo-Json | Write-Host
Write-Host ""

# ==============================================================================
# 4. TAG BATCH - PROCESS DIRECTORY
# ==============================================================================
# Tagge alle Bilder in einem Verzeichnis rekursiv

Write-Host "=== Tag Batch (Directory) ===" -ForegroundColor Cyan

$body = @{
    image_path = "C:\Users\YourUser\Pictures"
    general_thresh = 0.35
    character_thresh = 0.85
    hide_rating_tags = $false
    character_tags_first = $false
    remove_separator = $false
    hierarchical_prefix = "wd"
    save_xmp = $true
    overwrite_tags = $false
} | ConvertTo-Json

$response = Invoke-RestMethod -Uri "http://localhost:8765/tag-batch" `
    -Method Post `
    -ContentType "application/json" `
    -Body $body

$response | ConvertTo-Json | Write-Host
Write-Host ""

# ==============================================================================
# HILFSFUNKTION: Batch-Upload von mehreren Dateien
# ==============================================================================

function Upload-MultipleImages {
    param(
        [string]$FolderPath,
        [float]$GeneralThreshold = 0.35,
        [float]$CharacterThreshold = 0.85,
        [bool]$SaveXMP = $false,
        [string]$Prefix = "wd"
    )
    
    Write-Host "Processing images in: $FolderPath" -ForegroundColor Yellow
    
    $images = Get-ChildItem -Path $FolderPath -Include *.jpg, *.jpeg, *.png -Recurse
    $total = $images.Count
    $processed = 0
    
    foreach ($image in $images) {
        $processed++
        Write-Host "[$processed/$total] Processing: $($image.Name)" -ForegroundColor Cyan
        
        try {
            $form = @{
                file = $image
                general_thresh = $GeneralThreshold.ToString()
                character_thresh = $CharacterThreshold.ToString()
                hide_rating_tags = "false"
                remove_separator = "true"
                hierarchical_prefix = $Prefix
                save_xmp = $SaveXMP.ToString().ToLower()
            }
            
            $response = Invoke-WebRequest -Uri "http://localhost:8765/tag-upload" `
                -Method Post `
                -Form $form
            
            $result = $response.Content | ConvertFrom-Json
            Write-Host "  ✓ Tagged with $($result.tags.Count) tags" -ForegroundColor Green
        }
        catch {
            Write-Host "  ✗ Error: $_" -ForegroundColor Red
        }
    }
    
    Write-Host "Batch processing complete!" -ForegroundColor Green
}

# Beispielaufruf (anpassen!):
# Upload-MultipleImages -FolderPath "C:\Users\YourUser\Pictures\MyImages" -SaveXMP $true

# ==============================================================================
# PARAMETER-ERKLÄRUNG
# ==============================================================================
# 
# general_thresh (0.0-1.0):
#   - Schwellenwert für allgemeine Tags
#   - Niedrigere Werte = mehr Tags erkannt
#   - Standard: 0.35, restriktiver: 0.5
#
# character_thresh (0.0-1.0):
#   - Schwellenwert für Charakter-Erkennungen
#   - Normalerweise höher als general_thresh
#   - Standard: 0.85
#
# hide_rating_tags (true/false):
#   - Wenn true: "safe", "questionable", "explicit" werden nicht zurückgegeben
#
# character_tags_first (true/false):
#   - Wenn true: Charakter-Tags stehen am Anfang
#
# remove_separator (true/false):
#   - Wenn true: "blue_hair" -> "blue hair"
#
# save_xmp (true/false):
#   - Wenn true: Tags werden in XMP-Datei gespeichert
#
# ==============================================================================

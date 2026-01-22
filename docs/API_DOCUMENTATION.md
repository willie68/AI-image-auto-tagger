# API Documentation

## REST API Server

The FastAPI server provides three main endpoints for image tagging operations with **multi-model support** and **intelligent model caching**.

### Features

- **🚀 On-Demand Model Loading**: Models are loaded only when first requested
- **💾 LRU Model Cache**: Keeps up to 3 models in memory (configurable)
- **🔄 Automatic Eviction**: Least recently used model is evicted when cache is full
- **🎯 Per-Request Model Selection**: Each API call can specify which model to use
- **📊 Cache Statistics**: Monitor which models are loaded via health endpoint

### Starting the Server

```bash
# Basic start (no models pre-loaded)
python server.py --port 8765

# With default model preference (but still loads on-demand)
python server.py --port 8765 --model wd-convnext-v3

# Available options
python server.py --help
```

**Options:**
- `-p, --port PORT` - Server port (default: 8765)
- `-m, --model MODEL_ID` - Default model for requests without model parameter (default: wd-convnext-v3)

**Available models:** `wd-vit-v3`, `wd-vit-large-v3`, `wd-eva-v3`, `wd-swinv2-v3`, `wd-convnext-v3`, `cl-tagger`, `camie-tagger-v2`

### API Endpoints

#### 1. Health Check & Cache Status

**GET /** - Check server status and model cache

**Response:**
```json
{
  "status": "running",
  "service": "AI Image Auto Tagger API",
  "version": "2.1.0",
  "model_cache": {
    "cached_models": ["wd-convnext-v3", "wd-eva-v3"],
    "cache_size": 2,
    "max_size": 3,
    "access_times": {
      "wd-convnext-v3": "2026-01-22T10:30:00",
      "wd-eva-v3": "2026-01-22T10:31:15"
    }
  },
  "available_models": ["wd-vit-v3", "wd-vit-large-v3", "wd-eva-v3", "wd-swinv2-v3", "wd-convnext-v3", "cl-tagger", "camie-tagger-v2"]
}
```

#### 2. Tag Single Image (Path-based)

**POST /tag** - Tag image from file path

**Request Body (JSON):**
```json
{
  "image_path": "/path/to/image.jpg",
  "model": "wd-convnext-v3",
  "general_thresh": 0.35,
  "character_thresh": 0.85,
  "hide_rating_tags": false,
  "character_tags_first": false,
  "remove_separator": false,
  "hierarchical_prefix": "wd",
  "save_xmp": false
}
```

**Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `image_path` | String | Required | Full path to image file |
| `model` | String | null | Model ID to use (e.g., 'wd-convnext-v3'). If not specified, uses server default |
| `general_thresh` | Float | 0.35 | General tags confidence threshold (0.0-1.0) |
| `character_thresh` | Float | 0.85 | Character tags confidence threshold (0.0-1.0) |
| `hide_rating_tags` | Boolean | false | Exclude rating tags (safe/questionable/explicit) |
| `character_tags_first` | Boolean | false | Place character tags first in output |
| `remove_separator` | Boolean | false | Replace underscores with spaces |
| `hierarchical_prefix` | String | "wd" | Prefix for hierarchical XMP tags |
| `save_xmp` | Boolean | false | Save tags to XMP sidecar file |

**Response:**
```json
{
  "status": "success",
  "message": "Successfully tagged image with 42 tags using wd-convnext-v3",
  "model": "SmilingWolf/wd-convnext-tagger-v3",
  "tags": ["1girl", "solo", "long_hair", "blue_eyes", "smile"],
  "tags_hierarchical": {
    "general": ["1girl", "solo", "long_hair"],
    "character": [],
    "rating": ["safe"]
  }
}
```

**cURL Example:**
```bash
# Use default model
curl -X POST "http://localhost:8765/tag" \
  -H "Content-Type: application/json" \
  -d '{
    "image_path": "/path/to/image.jpg",
    "save_xmp": true,
    "hierarchical_prefix": "wd"
  }'

# Use specific model
curl -X POST "http://localhost:8765/tag" \
  -H "Content-Type: application/json" \
  -d '{
    "image_path": "/path/to/image.jpg",
    "model": "wd-eva-v3",
    "save_xmp": true
  }'
```

#### 3. Tag Uploaded Image (Multipart)

**POST /tag-upload** - Upload and tag image file

**Request (Multipart Form Data):**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `file` | File | Required | Image file (jpg, png, gif, webp, bmp, tiff) |
| `model` | String | null | Model ID to use (optional) |
| `general_thresh` | Float | 0.35 | General tags threshold |
| `character_thresh` | Float | 0.85 | Character tags threshold |
| `hide_rating_tags` | Boolean | false | Hide rating tags |
| `character_tags_first` | Boolean | false | Character tags first |
| `remove_separator` | Boolean | false | Remove underscores |
| `hierarchical_prefix` | String | "wd" | XMP hierarchical prefix |
| `save_xmp` | Boolean | false | Save XMP sidecar (for temp file) |

**Response:**
```json
{
  "status": "success",
  "message": "Successfully tagged image with 38 tags using wd-convnext-v3",
  "model": "SmilingWolf/wd-convnext-tagger-v3",
  "tags": ["1girl", "solo", "long_hair", "blue_eyes"],
  "rating": "safe",
  "general_tags": ["1girl", "solo"],
  "character_tags": []
}
```

**cURL Example:**
```bash
curl -X POST "http://localhost:8765/tag-upload" \
  -F "file=@/path/to/image.jpg" \
  -F "general_thresh=0.35" \
  -F "character_thresh=0.85" \
  -F "save_xmp=false"
```

**PowerShell Example:**
```powershell
$form = @{
    file = Get-Item 'C:\Images\image.jpg'
    general_thresh = '0.35'
    character_thresh = '0.85'
    remove_separator = 'false'
}
Invoke-WebRequest -Uri "http://localhost:8765/tag-upload" `
  -Form $form -Method Post
```

**Python Example:**
```python
import requests

with open("image.jpg", "rb") as f:
    files = {"file": f}
    data = {
        "general_thresh": 0.35,
        "character_thresh": 0.85,
        "save_xmp": False
    }
    response = requests.post(
        "http://localhost:8765/tag-upload",
        files=files,
        data=data
    )
    print(response.json())
```

#### 4. Batch Process Directory

**POST /tag-batch** - Process all images in directory

**Request Body (JSON):**
```json
{
  "image_path": "/path/to/images",
  "recursive": true,
  "general_thresh": 0.35,
  "character_thresh": 0.85,
  "hide_rating_tags": false,
  "character_tags_first": false,
  "remove_separator": false,
  "hierarchical_prefix": "wd",
  "save_xmp": true,
  "overwrite_tags": false
}
```

**Parameters:**
- All parameters from `/tag` endpoint
- `recursive` (Boolean, default: false) - Process subdirectories
- `overwrite_tags` (Boolean, default: false) - Overwrite existing tags

**Response:**
```json
{
  "status": "success",
  "processed_files": 42,
  "skipped_files": 3,
  "message": "Processed 42 files, skipped 3 files"
}
```

**cURL Example:**
```bash
curl -X POST "http://localhost:8765/tag-batch" \
  -H "Content-Type: application/json" \
  -d '{
    "image_path": "/path/to/images",
    "recursive": true,
    "save_xmp": true,
    "hierarchical_prefix": "wd"
  }'
```

### Error Responses

**400 Bad Request** - Invalid parameters
```json
{
  "detail": "Unsupported file format"
}
```

**404 Not Found** - File/directory not found
```json
{
  "detail": "File not found: /path/to/image.jpg"
}
```

**500 Internal Server Error** - Processing failed
```json
{
  "detail": "Error processing image: ..."
}
```

### Interactive API Documentation

Visit `http://localhost:8765/docs` for Swagger UI with interactive API testing.

### Postman Collection

Import [Postman_Collection.json](../Postman_Collection.json) for ready-to-use API requests.

### Model Selection via API

Override the active model using the `--model` parameter when starting the server:

```bash
# Use fastest model
python server.py --port 8765 --model wd-convnext-v3

# Use highest quality model
python server.py --port 8765 --model wd-eva-v3

# Use balanced model
python server.py --port 8765 --model wd-vit-v3
```

See [MODELS.md](MODELS.md) for detailed model comparison.

### Rate Limiting & Performance

- No built-in rate limiting (add nginx/proxy if needed)
- First request loads model (~2-5s startup)
- Subsequent requests: ~0.1-1s per image (depending on model/hardware)
- Supports CUDA acceleration for faster inference
- Multipart uploads use temporary files (auto-cleaned)

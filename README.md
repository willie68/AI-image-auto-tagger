# AI Image Auto Tagger

![ScreenCap.png](ScreenCap.png)


The successor of WD14 tagger and an alternative to DeepDanbooru - now with dual AI model support for comprehensive image tagging (optimized for digiKam, MCSPhotoIndex, and other gallery systems). Now featuring both **wd-vit-tagger-v3** for category-based tagging and **RAM+ (Recognize Anything Model)** for open-vocabulary tag recognition.

## Features

### Tagging Models
- **WD-v3 (Waifusion Diffusion v3)**: Categorized tagging (General, Character, Rating) by SmilingWolf
- **RAM+ (Recognize Anything Plus)**: Open-vocabulary object and concept recognition
- **Combined Mode**: Use both models for comprehensive tagging coverage

### Output & Format
- **Multiple output modes**: XMP sidecars, image metadata (IPTC/XMP:Subject), or plain text files
- **Hierarchical tagging**: Separate prefixes for WD-v3 and RAM+ tags (e.g., `wd|tag`, `rm|tag`)
- **Batch processing**: Recursive directory scanning with optional overwriting
- **RAW support**: Full support for RAW formats (NEF, CR2, ARW, DNG, etc.)

### User Features
- **REST API Server**: FastAPI endpoint for integration with MCSPhotoIndex and other systems
- **Flexible thresholds**: Configurable confidence thresholds for tag detection
- **Tag filtering**: Hide rating tags, customize tag order, remove underscores
- **Metadata preservation**: Optional merging with existing tags

## Models

### WD-v3 (SmilingWolf/wd-vit-tagger-v3)
- Category-based tagging: Rating, General, Character
- Pre-defined vocabulary (~8500 tags)
- ONNX-based inference for fast CPU/GPU processing
- Optimized for anime/illustration images

### RAM+ (xinyu1205/recognize-anything-plus-model)
- Open-vocabulary object detection
- Recognizes arbitrary concepts in images
- PyTorch-based with Swin Transformer backbone
- Complementary to WD-v3 for broader coverage

## Installation

### Requirements
- Python 3.10+ 
- CUDA-capable GPU (optional but recommended for RAM+)
- ExifTool 12.15+ (for metadata writing)

### Setup

1. **Clone repository**
   ```bash
   git clone https://github.com/Deiwulf/AI-image-auto-tagger.git
   cd AI-image-auto-tagger
   ```

2. **Create virtual environment** (recommended)
   ```bash
   python -m venv venv
   # Windows
   venv\scripts\activate
   # Linux/Mac
   source venv/bin/activate
   ```

3. **Install base requirements**
   ```bash
   pip install -r requirements.txt
   ```

4. **Install RAM+ model** (for combined/RAM-only tagging)
   ```bash
   pip install git+https://github.com/xinyu1205/Recognize-Anything-in-the-Wild
   ```

5. **Optional: Optimize PyTorch for your system**
   Visit https://pytorch.org/get-started/locally/ for GPU-accelerated versions

## Usage

### FastAPI REST Server (Recommended for MCSPhotoIndex)

Start the server:
```bash
python server.py --port 8765
```

Server endpoints:
- `GET /` - Health check
- `POST /tag` - Tag image with WD-v3 only
- `POST /tag-ram` - Tag image with RAM+ only
- `POST /tag-combined` - Tag image with both WD-v3 and RAM+
- `POST /tag-batch` - Batch process directory

Example API call (WD-v3 only):
```bash
curl -X POST "http://localhost:8765/tag" \
  -H "Content-Type: application/json" \
  -d '{
    "image_path": "/path/to/image.jpg",
    "save_xmp": true,
    "general_thresh": 0.35,
    "character_thresh": 0.85
  }'
```

Example API call (RAM+ only):
```bash
curl -X POST "http://localhost:8765/tag-ram" \
  -H "Content-Type: application/json" \
  -d '{
    "image_path": "/path/to/image.jpg",
    "save_xmp": true,
    "hierarchical_prefix": "rm",
    "timeout": 60
  }'
```

Example API call (combined tagging):
```bash
curl -X POST "http://localhost:8765/tag-combined" \
  -H "Content-Type: application/json" \
  -d '{
    "image_path": "/path/to/image.jpg",
    "save_xmp": true,
    "wd_prefix": "wd",
    "ram_prefix": "rm",
    "general_thresh": 0.35,
    "character_thresh": 0.85
  }'
```

API Documentation: Visit `http://localhost:8765/docs` for interactive Swagger UI

### Command Line (Batch Processing)

**WD-v3 only:**
```bash
python command.py -p "/path/to/images" --models wd
```

**RAM+ only:**
```bash
python command.py -p "/path/to/images" --models ram
```

**Both models:**
```bash
python command.py -p "/path/to/images" --models both
```

**Options:**
```
  -r, --recursive              Process subdirectories
  -g, --general_thresh FLOAT   General tag threshold (WD, default: 0.35)
  -c, --character_thresh FLOAT Character tag threshold (WD, default: 0.85)
  --hide_rating_tags          Don't include rating tags
  -s, --remove_separator      Replace underscores with spaces
  -w, --overwrite_tags        Overwrite existing metadata
  -o, --output_to TYPE        Output mode: Text, Metadata, XMP (default: XMP)
```

### MCSPhotoIndex Integration

The REST API integrates seamlessly with MCSPhotoIndex:

```go
// In MCSPhotoIndex config
aiTagger:
  port: 8765
  
tagImport:
  useAITagger: true
  combined: true  # Use both WD-v3 and RAM+
```

The background tag import service will automatically call both endpoints and merge results.

## Output Examples

### XMP Sidecar Format
```xml
<rdf:li>wd|1girl</rdf:li>
<rdf:li>wd|blue_hair</rdf:li>
<rdf:li>rm|person</rdf:li>
<rdf:li>rm|outdoor_scene</rdf:li>
```

### Metadata Format
Tags stored in:
- `XMP:Subject` (primary)
- `IPTC:Keywords` (backup)

### Text File Format
```
wd|tag1, wd|tag2, rm|tag3, rm|tag4
```

## Performance Notes

- **WD-v3**: ~100-200ms per image (GPU), ~500ms (CPU)
- **RAM+**: ~1-3s per image (GPU), ~10-30s (CPU)
- **Combined**: ~3-5s per image (GPU with parallel batching)

GPU acceleration requires CUDA-compatible NVIDIA GPU. CPU fallback is automatic.

## Troubleshooting

### "No module named 'ram'"
Install RAM+ model:
```bash
pip install git+https://github.com/xinyu1205/Recognize-Anything-in-the-Wild
```

### CUDA out of memory
Reduce batch size or use CPU mode:
```bash
export CUDA_VISIBLE_DEVICES=""  # Force CPU
python server.py
```

### ExifTool not found
Install ExifTool from https://exiftool.org and add to PATH, or run as admin.

### CUDA not availble
Ensure compatible NVIDIA GPU and correct PyTorch version with CUDA support. For Cuda 13, see https://onnxruntime.ai/docs/install/#nightly-for-cuda-13x

## Disclaimer

Thoroughly tested on Windows. Always back up your image collection before batch processing. Report issues if any.

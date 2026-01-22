# AI Image Auto Tagger

![ScreenCap.png](ScreenCap.png)


The successor of WD14 tagger and an alternative to DeepDanbooru - now  with a metadata saving feature for NSFW-oriented gallery tagging  (optimized for digiKam). Currently using wd-vit-tagger-v3 model by  SmilingWolf which is newer than WD14 and latest DeepDanbooru. Using CUDA and ONNX library over Gradio WEBUI. Tested on Windows.

## Features

### Tagging Models
- **WD-v3 (Waifusion Diffusion v3)**: Categorized tagging (General, Character, Rating) by SmilingWolf
- **WD-v3 Large**: Enhanced model with larger capacity for improved accuracy
- **WD-EVA-v3**: Vision Transformer based model (EVA02) for high-quality tagging
- **WD-swinv2-v3**: Swin Transformer v2 based model
- **WD-ConvNeXt-v3**: Convolutional Neural Network based model (faster inference)
- **CL-Tagger**: Community-driven general-purpose tagger
- **CAMIE-Tagger-v2**: Alternative tagging model

### Output & Format
- **Multiple output modes**: XMP sidecars, image metadata (IPTC/XMP:Subject), or plain text files
- **Hierarchical tagging**: Prefixes for different models (e.g. `wd|tag`, `rm|tag`)
- **Batch processing**: Recursive directory scanning with optional overwriting
- **Supported formats**: JPG, PNG, GIF, BMP, WebP, TIFF

### User Features
- **🚀 Multi-Model Support**: Load multiple models simultaneously with intelligent caching
  - **On-demand loading**: Models loaded only when requested
  - **LRU cache**: Keep up to 3 models in memory (configurable)
  - **Per-request selection**: Choose different models for each API call
  - **Automatic eviction**: Least recently used model removed when cache is full
- **REST API Server**: FastAPI endpoints for integration with MCSPhotoIndex and other systems
  - `/tag` - Tag single image from file path (JSON) with optional model parameter
  - `/tag-batch` - Batch process directory (JSON) with optional model parameter
  - `/tag-upload` - Upload and tag image with multipart form data + model selection
  - `/` - Health check with cache statistics and available models
- **Flexible thresholds**: Configurable confidence thresholds for tag detection
- **Tag filtering**: Hide rating tags, customize tag order, remove underscores
- **Metadata preservation**: Optional merging with existing tags

## Models

### Available Models

| Model | ID | Accuracy | Speed | Memory | Best For |
|-------|----|-----------| ------|--------|----------|
| **WD-v3** | `wd-vit-v3` | Medium | Fast | Low | Balanced performance |
| **WD-v3 Large** | `wd-vit-large-v3` | High | Medium | Medium | Better accuracy |
| **WD-EVA-v3** | `wd-eva-v3` | Highest | Slower | High | Maximum quality |
| **WD-swinv2-v3** | `wd-swinv2-v3` | Medium | Medium | Medium | Alternative approach |
| **WD-ConvNeXt-v3** | `wd-convnext-v3` | High | Fastest | Low | Speed-optimized |
| **CL-Tagger** | `cl-tagger` | Medium | Fast | Low | General-purpose |
| **CAMIE-Tagger-v2** | `camie-tagger-v2` | Medium | Fast | Low | Alternative model |

### WD-v3 Model Family (SmilingWolf)
All WD-v3 models support:
- Category-based tagging: Rating, General, Character
- Pre-defined vocabulary (~8500 tags)
- ONNX-based inference for fast CPU/GPU processing
- Optimized for anime/illustration images

### Switching Models

You can select different models for each entry point:

**Server:**
```bash
python server.py --port 8765 --model wd-convnext-v3 --workers 4
```

**CLI:**
```bash
python command.py -p "C:\Images" --model wd-eva-v3
```

**GUI:**
```bash
python gui.py --model wd-vit-v3
```

See [Model Selection Guide](docs/MODELS.md) for detailed comparison and recommendations.

## Installation

### Requirements
- Python 3.10+ 
- CUDA-capable GPU (optional)
- ExifTool 12.15+ (for metadata writing)

### Setup

1. **Clone repository**

   ```bash
   git clone https://github.com/Deiwulf/AI-image-auto-tagger.git
   cd AI-image-auto-tagger
   ```

2. **Create virtual environment** (recommended)

   ```bash
   python -m venv .venv
   # Windows
   .venv\scripts\activate
   # Linux/Mac
   source .venv/bin/activate
   ```

3. Install requirements (for GPU/CUDA Support)
   First install pytorch for Cuda support (here we install everything for the latest cuda 13)
   ``` 
   pip3 install torch torchvision --index-url https://download.pytorch.org/whl/cu130
   ```

   Second install onnxruntime for cuda
   see https://onnxruntime.ai/docs/install/#nightly-for-cuda-13x

   ```shell
   pip install coloredlogs flatbuffers numpy packaging protobuf sympy
   pip install --pre --index-url https://aiinfra.pkgs.visualstudio.com/PublicPackages/_packaging/ort-cuda-13-nightly/pypi/simple/ onnxruntime-gpu
   ```

   

4. **Install base requirements**

   ```bash
   pip install -r requirements.txt
   ```

5. **Optional: Optimize PyTorch for your system**
   Visit https://pytorch.org/get-started/locally/ for GPU-accelerated versions

## Usage

### FastAPI REST Server (Recommended for MCSPhotoIndex)

Start the server:
```bash
# Start with default model (on-demand loading)
python server.py --port 8765

# Start with 4 workers for parallel request handling
python server.py --port 8765 --workers 4

# Set default model preference
python server.py --port 8765 --model wd-convnext-v3 --workers 4
```

**🚀 NEW: Multi-Model Support**
- On-demand model loading (no pre-loading)
- LRU cache for multiple models (up to 3 by default)
- Per-request model selection
- Automatic memory management
- **Parallel processing**: Configure workers for concurrent requests (default: 4)
  - RTX 2000 (8GB): 4-6 workers recommended
  - RTX 5080 (16GB): 6-8 workers recommended

Server endpoints:
- `GET /` - Health check, cache status and available models
- `POST /tag` - Tag single image with file path (JSON request) + optional model selection
- `POST /tag-batch` - Batch process directory (JSON request) + optional model selection
- `POST /tag-upload` - Upload and tag image (Multipart form data) + optional model selection

#### Example 1: Tag image from file path
```bash
# Use default model
curl -X POST "http://localhost:8765/tag" \
  -H "Content-Type: application/json" \
  -d '{
    "image_path": "/path/to/image.jpg",
    "save_xmp": true,
    "general_thresh": 0.35,
    "character_thresh": 0.85,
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

#### Example 2: Tag image by uploading file
```bash
# Upload with default model
curl -X POST "http://localhost:8765/tag-upload" \
  -F "file=@/path/to/image.jpg" \
  -F "general_thresh=0.35" \
  -F "character_thresh=0.85" \
  -F "save_xmp=false"

# Upload with specific model
curl -X POST "http://localhost:8765/tag-upload" \
  -F "file=@/path/to/image.jpg" \
  -F "model=wd-convnext-v3" \
  -F "general_thresh=0.35"
```

#### Example 3: Batch process directory
```bash
curl -X POST "http://localhost:8765/tag-batch" \
  -H "Content-Type: application/json" \
  -d '{
    "image_path": "/path/to/images",
    "model": "wd-convnext-v3",
    "save_xmp": true,
    "general_thresh": 0.35,
    "character_thresh": 0.85,
    "hierarchical_prefix": "wd"
  }'
```

#### Example 4: Check cache status
```bash
curl http://localhost:8765/
```

**API Documentation:** Visit `http://localhost:8765/docs` for interactive Swagger UI

**Detailed API Reference:** See [API Documentation](docs/API_DOCUMENTATION.md) for complete endpoint descriptions and examples

### Command Line (Batch Processing)

**Basic usage:**
```bash
python command.py -p "/path/to/images"
```

**With custom thresholds:**
```bash
python command.py -p "/path/to/images" -g 0.35 -c 0.85 --recursive
```

**Full options:**
```bash
python command.py -p "/path/to/images" \
  --recursive \
  --general_thresh 0.35 \
  --character_thresh 0.85 \
  --output_to XMP \
  --hierarchical_prefix wd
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

### API Upload Feature (NEW)

The `/tag-upload` endpoint allows uploading images directly without pre-existing files on the server.

**Supported formats:** JPG, JPEG, PNG, GIF, WebP, BMP, TIFF

**Upload with Postman:**
1. Import [Postman_Collection.json](Postman_Collection.json) into Postman
2. Select "Tag Image (Multipart Upload)" request
3. Choose your image file and send

**Upload with PowerShell:**
```powershell
$form = @{
    file = Get-Item 'image.jpg'
    general_thresh = '0.35'
    character_thresh = '0.85'
}
Invoke-WebRequest -Uri "http://localhost:8765/tag-upload" -Form $form -Method Post
```

**Upload with Python:**
```python
import requests

files = {"file": open("image.jpg", "rb")}
data = {
    "general_thresh": 0.35,
    "character_thresh": 0.85,
    "save_xmp": False
}
response = requests.post("http://localhost:8765/tag-upload", files=files, data=data)
print(response.json()["tags"])
```

For more upload examples, see:
- [API Documentation](docs/API_DOCUMENTATION.md) - Complete API reference with all endpoints
- [curl_examples.sh](curl_examples.sh) - Shell/cURL examples
- [powershell_examples.ps1](powershell_examples.ps1) - PowerShell examples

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

## Documentation

- **[API Documentation](docs/API_DOCUMENTATION.md)** - Complete REST API reference
- **[Model Selection Guide](docs/MODELS.md)** - Model comparison and selection
- **[Postman Collection](Postman_Collection.json)** - Import for easy API testing
- **[cURL Examples](curl_examples.sh)** - Shell/Bash examples
- **[PowerShell Examples](powershell_examples.ps1)** - Windows PowerShell examples

## Troubleshooting

### CUDA out of memory
Reduce batch size or use CPU mode:
```bash
export CUDA_VISIBLE_DEVICES=""  # Force CPU
python server.py
```

### ExifTool not found
Install ExifTool from https://exiftool.org and add to PATH, or run as admin.

### CUDA not available
Ensure compatible NVIDIA GPU and correct PyTorch version with CUDA support. For CUDA 13, see https://onnxruntime.ai/docs/install/#nightly-for-cuda-13x

### Model selection
See [Model Selection Guide](docs/MODELS.md) for detailed model comparison and recommendations.

## Disclaimer

Thoroughly tested on Windows. Always back up your image collection before batch processing. Report issues if any.

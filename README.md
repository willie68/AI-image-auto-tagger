# AI Image Auto Tagger

![ScreenCap.png](ScreenCap.png)

Advanced AI-powered image tagger with GPU acceleration. Successor to WD14 tagger, using state-of-the-art Waifusion Diffusion (WD) models. Features REST API, batch processing, and intelligent model caching.

## 🚀 Quick Start

```bash
# 1. Installation (5 minutes)
python -m venv venv
venv\Scripts\activate  # Windows
pip install -r requirements.txt

# 2. Verify Installation
python verify_installation.py

# 3. Start API Server
python server.py --port 8765

# 4. Open API Docs
# Visit: http://localhost:8765/docs
```

## 📊 Features

### Tagging Models
- **WD-v3**: Balanced performance (fast & accurate)
- **WD-v3 Large**: Enhanced accuracy
- **WD-EVA-v3**: Highest quality (vision transformer)
- **WD-swinv2-v3**: Alternative architecture
- **WD-ConvNeXt-v3**: Fastest inference
- **CAMIE-Tagger-v2**: Complementary model

### Core Capabilities
- **🎯 Multi-Model Support**: Load multiple models with LRU caching
- **🔌 REST API**: FastAPI endpoints for `/tag`, `/tag-batch`, `/tag-upload`
- **💾 Multiple Output Formats**: Metadata (IPTC/XMP), XMP sidecars, text files
- **⚡ GPU Acceleration**: ONNX Runtime with CUDAExecutionProvider
- **🏷️ Flexible Configuration**: Custom thresholds, tag filtering, hierarchical prefixes
- **🔄 Batch Processing**: Recursive directory scanning with intelligent caching

## ⚡ Hardware Acceleration

Eva/WD Tagging Models use ONNX Runtime with GPU acceleration via CUDAExecutionProvider when available.

**Performance:**

- **GPU Enabled**: ~2-5 seconds per image
- **CPU Only**: ~15-20 seconds per image (4-6x slower)

GPU setup is in [Installation](#-installation) below. A current NVIDIA driver is enough. The CUDA Toolkit is not required.

## 📥 Installation

### Requirements

- Python 3.10+
- NVIDIA Game Ready or Studio driver whose `nvidia-smi` reports CUDA Version 13.x (optional GPU; CPU fallback works without it)
- ExifTool 12.15+ (for metadata writing)

CUDA runtime libraries (cuBLAS, cuDNN) come from the Python wheels in `requirements.txt`. Do not install the CUDA Toolkit for this project. If an older Toolkit is still on `PATH` or in `CUDA_PATH` / `CUDA_PATH_V13_0` / `CUDA_PATH_V13_1`, remove those entries so the loader does not search the uninstalled `bin` directories.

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

3. **Install requirements**

   ```bash
   pip install -r requirements.txt
   ```

   This installs `torch==2.14.1+cu130` from the PyTorch CUDA 13 index and `onnxruntime-gpu[cuda,cudnn]` from PyPI. Both ship the CUDA 13 runtime, so no separate Toolkit or ONNX nightly index is required.

### Verify Installation

```bash
python verify_installation.py
```

Expected output: `✅ ALL TESTS PASSED - System is ready for production!`

## 🧪 Development

For local development and regression tests, install pytest in the same environment:

```bash
pip install pytest
```

Run the test suite with:

```bash
python -m pytest
```

For a single test file:

```bash
python -m pytest tests/test_server_persistence.py
```

## 🔌 API Usage

### Start Server
```bash
python server.py --port 8765 --workers 1
```

### Tag Image (GPU)
```bash
curl -X POST http://localhost:8765/tag \
  -H "Content-Type: application/json" \
  -d '{
    "image_path": "/path/to/image.jpg",
    "model": "wd-eva-v3",
    "general_thresh": 0.35,
    "character_thresh": 0.85
  }'
```

### Swagger UI
Open http://localhost:8765/docs for interactive API documentation

## 🎛️ Configuration

### Environment Variables
```bash
# Model cache size (number of models to keep in memory)
MAX_CACHED_MODELS=3

# Max worker threads for parallel processing
MAX_WORKER_THREADS=10

# Min file size to process (in bytes)
MIN_FILE_SIZE_BYTES=1024
```

### Default Thresholds
- **General Tags**: 0.35 (35% confidence)
- **Character Tags**: 0.85 (85% confidence)
- **Hide Rating Tags**: Yes
- **Remove Separator**: No (keep underscores)

## 📋 Models Performance

| Model | Speed | Accuracy | Memory | Quality |
|-------|-------|----------|--------|---------|
| wd-convnext-v3 | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | Low | High |
| wd-vit-v3 | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ | Medium | High |
| wd-vit-large-v3 | ⭐⭐⭐ | ⭐⭐⭐⭐⭐ | Medium | Highest |
| wd-eva-v3 | ⭐⭐⭐ | ⭐⭐⭐⭐⭐ | High | **Highest** |
| wd-swinv2-v3 | ⭐⭐⭐ | ⭐⭐⭐⭐ | Medium | High |
| camie-tagger-v2 | ⭐⭐⭐⭐ | ⭐⭐⭐ | Low | Medium |

## 🐛 Troubleshooting

### GPU Not Detected
```bash
nvidia-smi
python verify_installation.py
```

`nvidia-smi` must show CUDA Version 13.x. `verify_installation.py` preloads the cuBLAS/cuDNN DLLs from the venv and reports whether PyTorch sees the GPU.

If the GPU is missing:
1. Install a current NVIDIA Game Ready or Studio driver (CUDA 13.x). The CUDA Toolkit is not required.
2. Remove leftover `CUDA_PATH`, `CUDA_PATH_V13_0`, `CUDA_PATH_V13_1`, and Toolkit `bin` directories from `PATH`.
3. Reinstall the wheels: `pip install -r requirements.txt`

### ImportError: Could not import module 'pipeline'
```bash
pip install --upgrade transformers
pip uninstall torchvision  # May conflict with Python 3.13
```

### Server won't start
```bash
# Check if port is in use
netstat -ano | findstr :8765

# Try different port
python server.py --port 9000
```

GPU checks are in the section above. Start the server with `python server.py --port 8765`.

## 🔄 Output Modes

### 1. Metadata (Default)
Saves tags to image IPTC and XMP metadata

```bash
python server.py --output-to Metadata
```

### 2. Text Files
Saves tags to separate `.txt` files

```bash
python server.py --output-to Text
```

### 3. XMP Sidecars
Creates `.xmp` sidecar files with hierarchical tags

```bash
python server.py --output-to XMP --hierarchical-prefix wd
```

## 📝 Output Examples

### JSON Response (API)
```json
{
  "status": "success",
  "model": "wd-eva-v3",
  "tags": ["1girl", "blue_hair", "sitting", ...],
  "tags_hierarchical": {
    "general": ["blue_hair", "sitting", ...],
    "character": ["1girl", ...],
    "rating": ["safe"]
  }
}
```

### Metadata Tags
```
IPTC:Keywords = [blue_hair, sitting, 1girl, safe, ...]
XMP:Subject = [blue_hair, sitting, 1girl, safe, ...]
```

## 🔧 Advanced Usage

### Batch Processing
```bash
python command.py \
  --input_folder /path/to/images \
  --recursive \
  --model wd-eva-v3 \
  --general_thresh 0.3 \
  --output_to Metadata
```

### With Existing Tags (No Overwrite)
```bash
python command.py \
  --input_folder /path/to/images \
  --overwrite_tags false
```

## 📚 Documentation

- **This README**: Installation, quick start, basic usage

## 📄 License

See [LICENSE](LICENSE) file

## 🙏 Acknowledgments

- **SmilingWolf** for WD Tagging Models
- **HuggingFace** for Transformers
- **Microsoft** for ONNX Runtime
- **FastAPI** for REST framework

See [GPU_CONFIGURATION.md](GPU_CONFIGURATION.md) for detailed setup and troubleshooting.

## Models

### Available Models

| Model | ID | Accuracy | Speed | Memory | Best For |
|-------|----|-----------| ------|--------|----------|
| **WD-v3** | `wd-vit-v3` | Medium | Fast | Low | Balanced performance |
| **WD-v3 Large** | `wd-vit-large-v3` | High | Medium | Medium | Better accuracy |
| **WD-EVA-v3** | `wd-eva-v3` | Highest | Slower | High | Maximum quality |
| **WD-swinv2-v3** | `wd-swinv2-v3` | Medium | Medium | Medium | Alternative approach |
| **WD-ConvNeXt-v3** | `wd-convnext-v3` | High | Fastest | Low | Speed-optimized |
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
python server.py --port 8765 --model wd-convnext-v3 --workers 1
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

## Usage

### FastAPI REST Server (Recommended for MCSPhotoIndex)

Start the server:
```bash
# Start with default model (on-demand loading)
python server.py --port 8765

# Start with the Windows-compatible single-worker fallback
python server.py --port 8765 --workers 1

# Set default model preference
python server.py --port 8765 --model wd-convnext-v3 --workers 1
```

**🚀 NEW: Multi-Model Support**
- On-demand model loading (no pre-loading)
- LRU cache for multiple models (up to 3 by default)
- Per-request model selection
- Automatic memory management
- **Parallel processing**: Configure workers for concurrent requests (Windows default: 1, Unix-like systems can use more)
  - Windows: use the single-worker fallback unless you are running in a Unix-like environment
  - Linux/macOS: higher worker counts may improve concurrency when enough resources are available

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
`nvidia-smi` must report CUDA Version 13.x. Runtime libraries come from `torch==2.14.1+cu130` and `onnxruntime-gpu[cuda,cudnn]` via `pip install -r requirements.txt`. A separate CUDA Toolkit is not used. Stale `CUDA_PATH` entries after uninstalling the Toolkit must be removed.

### Model selection
See [Model Selection Guide](docs/MODELS.md) for detailed model comparison and recommendations.

## Disclaimer

Thoroughly tested on Windows. Always back up your image collection before batch processing. Report issues if any.

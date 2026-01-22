# Model Selection via Command Line

## Overview

All three entry points (REST API Server, CLI, and Gradio UI) now support model selection via command-line arguments or configuration.

## 1. REST API Server (server.py)

### Basic Usage

```bash
python server.py --port 8765
python server.py --port 8765 --model wd-convnext-v3
python server.py -p 8765 -m wd-eva-v3
```

### Arguments

```
-p, --port PORT              HTTP port to bind to (default: 8765)
-m, --model MODEL_ID         Model to use for tagging
-h, --help                   Show this help message
```

### Available Models

| ID | Model Name | Best For |
|----|-----------|----------|
| `wd-vit-v3` | WD-v3 | Balanced performance |
| `wd-vit-large-v3` | WD-v3 Large | Better accuracy |
| `wd-eva-v3` | WD-EVA-v3 | Highest accuracy |
| `wd-swinv2-v2` | WD-SwinV2-v2 | Alternative approach |
| `wd-convnext-v3` | WD-ConvNeXt-v3 | Fastest inference |
| `cl-tagger` | CL-Tagger | General-purpose |
| `camie-tagger-v2` | CAMIE-Tagger-v2 | Alternative model |

### Examples

```bash
# Use WD-ConvNeXt-v3 (fastest)
python server.py --port 8765 --model wd-convnext-v3

# Use WD-EVA-v3 (best accuracy)
python server.py --port 8765 --model wd-eva-v3

# Show all options
python server.py --help
```

### Output

```
Starting AI Image Auto Tagger API Server on port 8765
Model: SmilingWolf/wd-convnext-tagger-v3
Binding to 0.0.0.0:8765
API Documentation: http://localhost:8765/docs
```

## 2. Command Line Interface (command.py)

### Basic Usage

```bash
python command.py -p "C:\Images"
python command.py -p "C:\Images" -m wd-convnext-v3
python command.py -p "C:\Images" --model wd-eva-v3 -r
```

### Arguments

```
-p, --path PATH              Path to image folder (required)
-m, --model MODEL_ID         Model to use (default: current ACTIVE_MODEL)
-r, --recursive              Process subdirectories recursively
-g, --general_thresh FLOAT   General tag threshold (0.0-1.0, default: 0.35)
-c, --character_thresh FLOAT Character tag threshold (0.0-1.0, default: 0.85)
--hide_rating_tags          Hide rating tags
--character_tags_first      Place character tags first
-s, --remove_separator      Remove underscores from tags
-w, --overwrite_tags        Overwrite existing metadata
-o, --output_to FORMAT       Output format: Text, Metadata, XMP (default: XMP)
-f, --hierarchical_prefix STR XMP prefix (default: wd)
-h, --help                  Show this help message
```

### Examples

```bash
# Basic usage with default model
python command.py -p "C:\Images" -r

# Use WD-ConvNeXt-v3 with custom thresholds
python command.py -p "C:\Images" -m wd-convnext-v3 -g 0.4 -c 0.85 -r

# Use WD-EVA-v3, save to XMP with custom prefix
python command.py -p "C:\Images" --model wd-eva-v3 --recursive -o XMP -f custom_prefix

# Use CL-Tagger without rating tags
python command.py -p "C:\Images" -m cl-tagger -r --hide_rating_tags

# Show all options
python command.py --help
```

### Output Example

```
Processing path: C:\Images
Using model: SmilingWolf/wd-convnext-tagger-v3
=== Running Image Tagger ===
Starting processing C:\Images
...
DONE -- Processed files: 25 -- Skipped files: 2
```

## 3. Gradio UI (wdv3tagger.py)

### Launch UI

```bash
python wdv3tagger.py
```

### Web Interface

The Gradio interface now includes a **Model Selector** dropdown:

1. Open the web UI (default: http://localhost:7860)
2. Select a model from the "Select Model" dropdown
3. Configure other parameters as needed
4. Click "Submit"

### Model Selection in UI

- Dropdown shows all available models
- Default model is the currently configured ACTIVE_MODEL
- Models display their ID for reference

### UI Parameters

- **Path**: Directory path with images
- **Model**: Dropdown to select AI model
- **Recursive**: Process subdirectories
- **General threshold**: Confidence threshold for general tags
- **Character threshold**: Confidence threshold for character tags
- **Hide rating tags**: Exclude rating tags
- **Character tags first**: Reorder tags
- **Remove separator**: Replace underscores with spaces
- **Overwrite tags**: Replace existing metadata
- **Prefix**: XMP hierarchical prefix
- **Output to**: Text, Metadata, or XMP

## 4. Changing Default Model (Permanent)

To permanently change the default model, edit [wdv3tagger.py](wdv3tagger.py) line ~134:

```python
# Old
ACTIVE_MODEL = "wd-convnext-v3"

# Change to desired model
ACTIVE_MODEL = "wd-eva-v3"
```

## Model Comparison

### Performance

| Model | Speed | Accuracy | Memory | GPU Support |
|-------|-------|----------|--------|-------------|
| WD-ConvNeXt-v3 | Fastest ⚡ | High | Low | Yes |
| WD-v3 | Fast | Medium | Low | Yes |
| WD-SwinV2-v2 | Medium | Medium | Medium | Yes |
| WD-v3 Large | Medium | High | Medium | Yes |
| WD-EVA-v3 | Slow | Highest | High | Yes |
| CL-Tagger | Fast | Medium | Low | Yes |
| CAMIE-Tagger-v2 | Fast | Medium | Low | Yes |

### Best Use Cases

**Fastest Processing**: `wd-convnext-v3`
- Best for real-time or batch processing large collections
- Still maintains good accuracy

**Best Accuracy**: `wd-eva-v3`
- Best for high-quality results
- Slower inference, requires more memory
- Recommended for important collections

**Balanced**: `wd-vit-v3` (original default)
- Good middle ground between speed and accuracy
- Lower resource requirements

**General Purpose**: `cl-tagger`
- Good alternative with different tag vocabulary
- Useful for non-anime images

## Examples by Use Case

### Fast Batch Processing
```bash
# CLI
python command.py -p "C:\MyImages" -m wd-convnext-v3 -r

# Server
python server.py --port 8765 --model wd-convnext-v3
```

### High Quality Results
```bash
# CLI
python command.py -p "C:\ImportantImages" -m wd-eva-v3 -r

# Server
python server.py --port 8765 --model wd-eva-v3
```

### Real-time API with Postman
```bash
# Start server with specific model
python server.py --model wd-convnext-v3

# API calls work with the selected model
POST http://localhost:8765/tag
```

## Help and Support

### Show Help for All Options

```bash
# Server
python server.py --help

# CLI
python command.py --help

# Gradio UI
python wdv3tagger.py --help
```

### Troubleshooting

**Model not loading**
- Check if the model ID is correct
- Verify internet connection (first time download)
- Check available disk space for model files (~2-5GB per model)

**Memory errors with large models**
- Use a smaller model (e.g., wd-convnext-v3)
- Reduce batch size if available
- Close other applications

**Slow performance**
- Enable GPU acceleration (CUDA)
- Switch to faster model (wd-convnext-v3)
- Check CPU/GPU usage

## Environment Variables

For advanced configuration, set environment variables:

```bash
# Use specific CUDA device
set CUDA_VISIBLE_DEVICES=0

# Force CPU mode
set CUDA_VISIBLE_DEVICES=""

# ONNX runtime optimization
set ORT_ENABLED_OPTIMIZATION_FLAG=all
```

## Integration with MCSPhotoIndex

The API server with custom model selection integrates seamlessly:

```bash
# Terminal 1: Start server with specific model
python server.py --port 8765 --model wd-convnext-v3

# Terminal 2: MCSPhotoIndex calls the API
# Configuration in MCSPhotoIndex will use the selected model
```

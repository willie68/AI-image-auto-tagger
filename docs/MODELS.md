# Model Selection Guide

## Overview

AI Image Auto Tagger supports 7 different AI models, each with different characteristics for accuracy, speed, and memory usage.

## Available Models

| Model | ID | Accuracy | Speed | Memory | Best For |
|-------|----|-----------| ------|--------|----------|
| **WD-v3** | `wd-vit-v3` | ⭐⭐⭐ | ⚡⚡⚡ | 💾 | Balanced performance (default) |
| **WD-v3 Large** | `wd-vit-large-v3` | ⭐⭐⭐⭐ | ⚡⚡ | 💾💾 | Better accuracy |
| **WD-EVA-v3** | `wd-eva-v3` | ⭐⭐⭐⭐⭐ | ⚡ | 💾💾💾 | Maximum quality |
| **WD-swinv2-v3** | `wd-swinv2-v3` | ⭐⭐⭐ | ⚡⚡ | 💾💾 | Alternative transformer |
| **WD-ConvNeXt-v3** | `wd-convnext-v3` | ⭐⭐⭐⭐ | ⚡⚡⚡⚡ | 💾 | Speed-optimized ⚡ |
| **CL-Tagger** | `cl-tagger` | ⭐⭐⭐ | ⚡⚡⚡ | 💾 | General-purpose |
| **CAMIE-Tagger-v2** | `camie-tagger-v2` | ⭐⭐⭐ | ⚡⚡⚡ | 💾 | Alternative model |

## Model Details

### WD-v3 Family (SmilingWolf)

All WD-v3 models support:
- **Categorized tagging**: Rating, General, Character
- **Pre-defined vocabulary**: ~8500 tags
- **ONNX inference**: Fast CPU/GPU processing
- **Optimized for**: Anime/illustration images

#### wd-vit-v3 (Default)
- Vision Transformer architecture
- Balanced accuracy and speed
- Good general-purpose choice
- Recommended for most users

#### wd-vit-large-v3
- Larger Vision Transformer
- Higher accuracy than base ViT
- Slightly slower but better results
- More memory required

#### wd-eva-v3
- EVA02 architecture (best quality)
- Highest accuracy of all models
- Slower inference time
- Highest memory usage
- Use for maximum quality

#### wd-swinv2-v3
- Swin Transformer v2 architecture
- Medium accuracy/speed
- Alternative to ViT models
- Good for different image types

#### wd-convnext-v3
- ConvNeXt architecture
- **Fastest inference** ⚡
- Still maintains high accuracy
- Low memory usage
- **Recommended for real-time/batch processing**

### Other Models

#### cl-tagger
- Community-driven model
- General-purpose tagging
- Fast inference
- Good alternative to WD models

#### camie-tagger-v2
- Alternative tagging approach
- Medium accuracy
- Fast processing
- Different tag vocabulary

## How to Select Models

### 1. REST API Server

```bash
# Specify model at server start
python server.py --port 8765 --model wd-convnext-v3
python server.py -p 8765 -m wd-eva-v3

# See all options
python server.py --help
```

**Available options:**
```
-m, --model {wd-vit-v3,wd-vit-large-v3,wd-eva-v3,wd-swinv2-v3,
             wd-convnext-v3,cl-tagger,camie-tagger-v2}
    AI model to use for tagging (default: wd-convnext-v3)
```

### 2. Command Line Interface

```bash
# Specify model for batch processing
python command.py -p "C:\Images" --model wd-convnext-v3
python command.py -p "C:\Images" -m wd-eva-v3 -r

# See all options
python command.py --help
```

**Available options:**
```
-m, --model {wd-vit-v3,wd-vit-large-v3,wd-eva-v3,wd-swinv2-v3,
             wd-convnext-v3,cl-tagger,camie-tagger-v2}
    AI model to use for tagging (default: wd-convnext-v3)
```

### 3. Gradio Web UI

```bash
# Specify default model at UI start
python gui.py --model wd-convnext-v3
python gui.py -m wd-eva-v3

# See all options
python gui.py --help
```

**Note:** The UI also has a model selector dropdown for changing models during runtime.

### 4. Programmatic (Python)

```python
import ai_tagger

# Use specific model
ai_tagger.ACTIVE_MODEL = "wd-convnext-v3"

# Tag images
status, processed, skipped = ai_tagger.tag_images(
    image_folder="C:\\Images",
    model="wd-eva-v3",  # Override at function call
    recursive=True,
    general_thresh=0.35,
    character_thresh=0.85
)
```

## Use Case Recommendations

### Real-time Processing / Fast Batch
```bash
python server.py --model wd-convnext-v3
python command.py -p "C:\Images" -m wd-convnext-v3 -r
```
**Why:** Fastest inference, low memory, still high accuracy

### Maximum Quality / Archival
```bash
python server.py --model wd-eva-v3
python command.py -p "C:\Images" -m wd-eva-v3 -r
```
**Why:** Best accuracy, highest quality tags

### Balanced / General Use
```bash
python server.py --model wd-vit-v3
python command.py -p "C:\Images" -m wd-vit-v3 -r
```
**Why:** Good balance of speed and accuracy (default)

### High Accuracy Batch
```bash
python command.py -p "C:\Images" -m wd-vit-large-v3 -r
```
**Why:** Better accuracy than base ViT, acceptable speed

### Alternative Approach
```bash
python server.py --model cl-tagger
python command.py -p "C:\Images" -m camie-tagger-v2
```
**Why:** Different tag vocabulary, good for comparison

## Performance Comparison

**Test setup:** RTX 3080, 10GB VRAM, 1920x1080 images

| Model | First Load | Per Image | Memory |
|-------|------------|-----------|--------|
| wd-convnext-v3 | 2.1s | 0.12s | 1.2GB |
| wd-vit-v3 | 2.3s | 0.18s | 1.5GB |
| wd-vit-large-v3 | 3.1s | 0.29s | 2.3GB |
| wd-eva-v3 | 4.2s | 0.51s | 3.1GB |
| wd-swinv2-v3 | 2.8s | 0.24s | 1.9GB |
| cl-tagger | 2.0s | 0.15s | 1.3GB |
| camie-tagger-v2 | 2.1s | 0.16s | 1.4GB |

**Note:** CPU inference is 10-50x slower depending on processor.

## Model Selection Best Practices

### For Production API Servers
✅ Use `wd-convnext-v3` for low latency  
✅ Use `wd-eva-v3` if quality > speed  
✅ Stick to one model per server instance

### For Batch Processing
✅ Use `wd-convnext-v3` for large batches  
✅ Use `wd-eva-v3` for archival/important images  
✅ Process overnight batches with high-quality models

### For Web UI / Interactive
✅ Use `wd-vit-v3` as default  
✅ Allow users to switch via dropdown  
✅ Show model info in UI

### For Integration (MCSPhotoIndex)
✅ Match model to your quality requirements  
✅ Document chosen model in config  
✅ Test performance before production

## Model Updates

Models are downloaded from HuggingFace Hub on first use:
- Cached in `~/.cache/huggingface/`
- ~100-500MB per model
- No manual download needed

**Check available models:**
```python
import ai_tagger
print(ai_tagger.MODELS.keys())
# dict_keys(['wd-vit-v3', 'wd-vit-large-v3', ...])
```

## Troubleshooting

### Model not found error
```
Error: Unknown model 'wd-v3'
Available models: wd-vit-v3, wd-vit-large-v3, ...
```
**Fix:** Use correct model ID from available list

### Out of memory error
```
CUDA out of memory
```
**Fix:** Use smaller model (`wd-convnext-v3`, `wd-vit-v3`) or CPU inference

### Slow inference
```
Each image takes >5 seconds
```
**Fix:** 
- Enable CUDA/GPU acceleration
- Use faster model (`wd-convnext-v3`)
- Check ONNX Runtime installation

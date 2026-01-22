# Command Line Model Selection - Quick Reference

## Quick Start

### Select Model for Server
```bash
python server.py --model wd-convnext-v3
python server.py -m wd-eva-v3
```

### Select Model for CLI
```bash
python command.py -p "C:\Images" --model wd-convnext-v3
python command.py -p "C:\Images" -m wd-eva-v3 -r
```

### See Available Models
```bash
python server.py --help
python command.py --help
```

## Available Models

```
wd-vit-v3           → Balanced (default)
wd-vit-large-v3     → Better accuracy
wd-eva-v3           → Best quality
wd-swinv2-v2        → Alternative
wd-convnext-v3      → Fastest ⚡
cl-tagger           → General purpose
camie-tagger-v2     → Alternative
```

## Common Commands

### Fast Processing (Real-time)
```bash
python server.py --port 8765 --model wd-convnext-v3
python command.py -p "C:\MyImages" -m wd-convnext-v3 -r
```

### Best Quality
```bash
python server.py --port 8765 --model wd-eva-v3
python command.py -p "C:\MyImages" -m wd-eva-v3 -r
```

### Balanced (Default)
```bash
python server.py --port 8765
python command.py -p "C:\MyImages" -r
```

## Help Options

```bash
# Full help with all available models
python server.py -h
python command.py -h
python command.py --help

# Just show help (don't run anything)
```

## Gradio UI Model Selection

Run: `python wdv3tagger.py`
- Model selector dropdown appears in web interface
- Select desired model before processing

## Model Performance

| Model | Speed | Quality | Memory |
|-------|-------|---------|--------|
| wd-convnext-v3 | ⚡⚡⚡ | ⭐⭐⭐ | Low |
| wd-vit-v3 | ⚡⚡ | ⭐⭐ | Low |
| wd-vit-large-v3 | ⚡ | ⭐⭐⭐ | Med |
| wd-eva-v3 | 🐢 | ⭐⭐⭐⭐ | High |

## See Full Documentation

→ [MODEL_SELECTION.md](MODEL_SELECTION.md)

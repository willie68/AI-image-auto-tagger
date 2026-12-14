import os
import numpy as np
import csv
import sys
import json
import pandas as pd
import torch
import onnxruntime as rt

# Load cuBLAS/cuDNN from the torch wheel or nvidia-* site-packages
# before any InferenceSession. The CUDA Toolkit on PATH is not used.
try:
    rt.preload_dlls()
except Exception as exc:
    print(f"⚠️  CUDA/cuDNN preload skipped: {exc}")

from PIL import Image, ImageFile

import threading
import concurrent.futures
import huggingface_hub
from exiftool import ExifToolHelper
from xmphandler import XMPHandler
from typing import Iterator, Dict, Tuple, Any
from collections import OrderedDict
from datetime import datetime

# ===== HUGGINGFACE HUB OPTIMIZATION =====
# Configure HuggingFace hub to handle redirects efficiently
# These settings help with slow startup caused by HuggingFace redirects

# Set timeout for HuggingFace downloads (default: 10s, can be overridden with HF_HUB_TIMEOUT env var)
_hf_timeout = int(os.getenv("HF_HUB_TIMEOUT", "30"))
os.environ.setdefault("HF_HUB_TIMEOUT", str(_hf_timeout))

# Enable high-performance transfer with Xet for faster repeated downloads
os.environ.setdefault("HF_XET_HIGH_PERFORMANCE", "1")

# Reduce verbosity from HuggingFace library
os.environ.setdefault("HF_HUB_VERBOSITY", "error")

print(f"⚙️  HuggingFace Hub configured: timeout={_hf_timeout}s")
# ==========================================

# Allow loading of truncated images (fixes "image file is truncated" errors)
ImageFile.LOAD_TRUNCATED_IMAGES = True

# ui needed to control some print statements
ui = False
#increase CSV limit for Flag report
max_int = sys.maxsize
while True:
    try:
        csv.field_size_limit(max_int)
        break
    except OverflowError:
        max_int = int(max_int / 10)

# Define the path to save the text files / Lokasi untuk menyimpan output tags (.txt)
output_path = './captions/'

# Minimum file size in bytes - files smaller than this will be skipped
MIN_FILE_SIZE_BYTES = 1024  # 1 KB

# Maximum number of parallel worker threads for image processing
MAX_WORKER_THREADS = 10

# Maximum number of models to keep in memory simultaneously.
# Configure with AI_TAGGER_MAX_CACHED_MODELS; default keeps memory usage low.
MAX_CACHED_MODELS = max(1, int(os.getenv("AI_TAGGER_MAX_CACHED_MODELS", "1")))


class ModelCache:
    """
    Thread-safe LRU cache for AI models with automatic eviction.
    Keeps models in memory and evicts least recently used when capacity is reached.
    """
    
    def __init__(self, max_models: int = MAX_CACHED_MODELS):
        self.max_models = max_models
        self.cache: OrderedDict[str, Tuple[Any, Any, int, str]] = OrderedDict()
        self.lock = threading.Lock()
        self.access_times: Dict[str, datetime] = {}
        
    def get(self, model_id: str) -> Tuple[Any, Any, int, str]:
        """
        Get model from cache or load it if not present.
        Returns: (model, tag_data, target_size, input_format)
        """
        with self.lock:
            # Check if model is already cached
            if model_id in self.cache:
                # Move to end (most recently used)
                self.cache.move_to_end(model_id)
                self.access_times[model_id] = datetime.now()
                print(f"📦 Using cached model: {model_id}")
                return self.cache[model_id]
            
            # Model not in cache - need to load it
            print(f"⏳ Loading model: {model_id}")
            
            # Check if we need to evict
            if len(self.cache) >= self.max_models:
                # Evict least recently used (first item)
                evicted_id = next(iter(self.cache))
                evicted_data = self.cache.pop(evicted_id)
                del self.access_times[evicted_id]
                print(f"🗑️  Evicted model from cache: {evicted_id}")
                
                # Try to free memory
                del evicted_data
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
            
            # Load the model
            model_data = self._load_model(model_id)
            
            # Add to cache
            self.cache[model_id] = model_data
            self.access_times[model_id] = datetime.now()
            
            print(f"✅ Model loaded and cached: {model_id}")
            print(f"📊 Cache status: {len(self.cache)}/{self.max_models} models")
            
            return model_data
    
    def _load_model(self, model_id: str) -> Tuple[Any, Any, int, str]:
        """Load model from disk/HuggingFace"""
        if model_id not in MODELS:
            raise ValueError(f"Unknown model: {model_id}")
        
        model_config = MODELS[model_id]
        
        # Download model files in parallel for better performance with HuggingFace redirects
        def _download_file(filename):
            return huggingface_hub.hf_hub_download(
                model_config.repo, 
                filename, 
                subfolder=model_config.subfolder
            )
        
        tag_data = None
        csv_path = None
        
        # Use ThreadPoolExecutor to download model and labels in parallel
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            model_future = executor.submit(_download_file, model_config.model_file)
            
            # Only download label file if configured
            label_future = None
            if model_config.label_filename:
                label_future = executor.submit(_download_file, model_config.label_filename)
            
            # Wait for model download
            model_path = model_future.result()
            
            # Wait for label download if applicable
            if label_future:
                csv_path = label_future.result()
                
                if csv_path.lower().endswith('.json'):
                    tag_data = load_tags_from_json(csv_path)
                else:
                    tag_data = load_tags_from_csv(csv_path)
        
        # Check CUDA availability
        cuda_available = False
        try:
            if torch.cuda.is_available():
                cuda_available = True
        except ImportError:
            pass
        
        # Create ONNX session
        sess_options = rt.SessionOptions()
        sess_options.log_severity_level = 2

        # Verhindert unnötiges Thread-Overhead bei GPU-Nutzung
        sess_options.intra_op_num_threads = 1
        sess_options.inter_op_num_threads = 1
        # Setzt das Graph-Optimierungslevel hoch (reduziert oft VRAM im Betrieb)
        sess_options.graph_optimization_level = rt.GraphOptimizationLevel.ORT_ENABLE_ALL

        # 2. CUDA-Provider-Optionen restriktiver konfigurieren
        # früher providers = ['CUDAExecutionProvider', 'CPUExecutionProvider'] if cuda_available else ['CPUExecutionProvider']
        if cuda_available:
            cuda_options = {
                'device_id': '0',
                # 'kSameAsRequested' und 'DEFAULT' minimieren den VRAM-Hunger drastisch.
                # Verhindert Out-Of-Memory (OOM) Fehler bei Grafikkarten mit <= 6GB VRAM.
                'arena_extend_strategy': 'kSameAsRequested',
                # Setzt ein hartes Limit pro Instanz (z. B. max 2 GB)
                # Passen Sie diesen Wert an, falls das Modell mehr braucht
                'gpu_mem_limit': str(3 * 1024 * 1024 * 1024), 
                # Nutzt sparsamere Algorithmen für Faltungen
                'cudnn_conv_algo_search': 'HEURISTIC'
            }
            providers = [('CUDAExecutionProvider', cuda_options), 'CPUExecutionProvider']
        else:
            providers = ['CPUExecutionProvider']
        
        model = rt.InferenceSession(
            model_path,
            providers=providers,
            sess_options=sess_options
        )
        
        # Log which provider is actually being used
        active_providers = model.get_provider_options().keys()
        if 'CUDAExecutionProvider' in active_providers:
            print(f"🎮 Model loaded on GPU (CUDA): {model_id}")
        else:
            print(f"🖥️  Model loaded on CPU: {model_id}")
        
        return (model, tag_data, model_config.target_size, model_config.input_format)
    
    def clear(self):
        """Clear all cached models"""
        with self.lock:
            self.cache.clear()
            self.access_times.clear()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            print("🧹 Model cache cleared")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        with self.lock:
            return {
                "cached_models": list(self.cache.keys()),
                "cache_size": len(self.cache),
                "max_size": self.max_models,
                "access_times": {k: v.isoformat() for k, v in self.access_times.items()}
            }


# Global model cache instance
model_cache = ModelCache(max_models=MAX_CACHED_MODELS)

# Model configuration
class ModelConfig:
    """Configuration for an image tagging model"""
    def __init__(self, name: str, repo: str, label_filename: str, subfolder: str, target_size: int, input_format: str, model_file: str):
        self.name = name
        self.repo = repo
        self.label_filename = label_filename
        self.subfolder = subfolder
        self.target_size = target_size
        self.input_format = input_format
        self.model_file = model_file


WD_EVA02_LARGE_MODEL = ModelConfig(
    name="SmilingWolf/wd-eva02-large-tagger-v3",
    repo="SmilingWolf/wd-eva02-large-tagger-v3",
    label_filename="selected_tags.csv",
    subfolder="",
    target_size=448,
    input_format="NHWC",
    model_file="model.onnx"
)

# Available models
MODELS = {
    "wd-vit-v3": ModelConfig(
        name="SmilingWolf/wd-vit-tagger-v3",
        repo="SmilingWolf/wd-vit-tagger-v3",
        label_filename="selected_tags.csv",
        subfolder="",
        target_size=448,
        input_format="NHWC",
        model_file="model.onnx"
    ),
    "wd-vit-large-v3": ModelConfig(
        name="SmilingWolf/wd-vit-large-tagger-v3",
        repo="SmilingWolf/wd-vit-large-tagger-v3",
        label_filename="selected_tags.csv",
        subfolder="",
        target_size=448,
        input_format="NHWC",
        model_file="model.onnx"
    ),
    "wd-eva02-large-tagger-v3": WD_EVA02_LARGE_MODEL,
    "wd-eva-v3": WD_EVA02_LARGE_MODEL,
    "wd-swinv2-v3": ModelConfig(
        name="SmilingWolf/wd-swinv2-tagger-v3",
        repo="SmilingWolf/wd-swinv2-tagger-v3",
        label_filename="selected_tags.csv",
        subfolder="",
        target_size=448,
        input_format="NHWC",
        model_file="model.onnx"
    ),
    "wd-convnext-v3": ModelConfig(
        name="SmilingWolf/wd-convnext-tagger-v3",
        repo="SmilingWolf/wd-convnext-tagger-v3",
        label_filename="selected_tags.csv",
        subfolder="",
        target_size=448,
        input_format="NHWC",
        model_file="model.onnx"
    ),
    "camie-tagger-v2": ModelConfig(
        name="Camais03/camie-tagger-v2",   
        repo="Camais03/camie-tagger-v2",
        label_filename="camie-tagger-v2-metadata.json",
        subfolder="",
        target_size=512,
        input_format="NCHW",
        model_file="camie-tagger-v2.onnx"
    )
}

# Select active model - change this to switch between models
ACTIVE_MODEL = "wd-convnext-v3" # Options: "wd-vit-v3", "wd-vit-large-v3", "wd-eva02-large-tagger-v3", "wd-eva-v3", "wd-swinv2-v3", "wd-convnext-v3", "camie-tagger-v2"

# File extension support and MIME type mapping
type_map = {
    'jpg': 'image/jpeg',
    'jpeg': 'image/jpeg',
    'png': 'image/png',
    'gif': 'image/gif',
    'bmp': 'image/bmp',
    'webp': 'image/webp'
}

# Download the model and labels
def download_model(model_repo, model_id):
    model_config = MODELS[model_id]
    csv_path = huggingface_hub.hf_hub_download(model_repo, model_config.label_filename, subfolder=model_config.subfolder)
    model_path = huggingface_hub.hf_hub_download(model_repo, model_config.model_file, subfolder=model_config.subfolder)
    return csv_path, model_path


def download_model_parallel(model_repo, model_id):
    """
    Download model files in parallel (labels and model file concurrently).
    This is faster than sequential downloads, especially with HuggingFace redirects.
    """
    model_config = MODELS[model_id]
    
    def _download_file(repo, filename, subfolder):
        return huggingface_hub.hf_hub_download(repo, filename, subfolder=subfolder)
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        # Start both downloads in parallel
        label_future = executor.submit(_download_file, model_repo, model_config.label_filename, model_config.subfolder)
        model_future = executor.submit(_download_file, model_repo, model_config.model_file, model_config.subfolder)
        
        # Wait for both to complete
        csv_path = label_future.result()
        model_path = model_future.result()
    
    return csv_path, model_path

# Image preprocessing function / Memproses gambar
def prepare_image(image, target_size, input_format="NHWC"):
    """
    Prepare image for model inference.
    
    Args:
        image: PIL Image object
        target_size: Target size for resizing (e.g., 448 or 224)
        input_format: Either "NHWC" (batch, height, width, channels) or 
                     "NCHW" (batch, channels, height, width)
    
    Returns:
        numpy array formatted according to input_format
    """
    canvas = None
    image_rgb = None
    padded_image = None
    resized_image = None
    
    try:
        canvas = Image.new("RGBA", image.size, (255, 255, 255))
        canvas.paste(image, mask=image.split()[3] if image.mode == 'RGBA' else None)
        image_rgb = canvas.convert("RGB")

        # Pad image to a square
        max_dim = max(image_rgb.size)
        pad_left = (max_dim - image_rgb.size[0]) // 2
        pad_top = (max_dim - image_rgb.size[1]) // 2
        padded_image = Image.new("RGB", (max_dim, max_dim), (255, 255, 255))
        padded_image.paste(image_rgb, (pad_left, pad_top))

        # Resize
        resized_image = padded_image.resize((target_size, target_size), Image.Resampling.LANCZOS)

        # Convert to numpy array BEFORE closing images
        image_array = np.asarray(resized_image, dtype=np.float32)[..., [2, 1, 0]]
        
        # Format according to model requirements
        if input_format.upper() == "NCHW":
            # Channels first: (batch, channels, height, width)
            result = np.expand_dims(image_array, axis=0)  # (height, width, channels) -> (1, height, width, channels)
            result = np.transpose(result, (0, 3, 1, 2))   # (1, height, width, channels) -> (1, channels, height, width)
        else:
            # Channels last (default): (batch, height, width, channels)
            result = np.expand_dims(image_array, axis=0)  # Add batch dimension
        
        return result
    finally:
        # Always close intermediate images to prevent memory leaks
        if canvas is not None:
            canvas.close()
        if image_rgb is not None:
            image_rgb.close()
        if padded_image is not None:
            padded_image.close()
        if resized_image is not None:
            resized_image.close()

# Load model and labels
class LabelData:
    """Store tag information with flexible category support"""
    def __init__(self, names, categories=None):
        self.names = names  # List of tag names indexed by position
        self.categories = categories or {}  # Dict: category_name -> list of indices
    
    # Backward compatibility properties
    @property
    def rating(self):
        return self.categories.get('rating', [])
    
    @property
    def general(self):
        return self.categories.get('general', [])
    
    @property
    def character(self):
        return self.categories.get('character', [])

def load_tags_from_csv(csv_path: str) -> LabelData:
    """Load tags from CSV format (selected_tags.csv)"""
    df = pd.read_csv(csv_path)
    
    # Map category numbers to category names
    category_mapping = {
        0: 'general',
        4: 'character',
        9: 'rating'
    }
    
    # Build categories dict dynamically
    categories = {}
    for cat_num, cat_name in category_mapping.items():
        indices = list(np.where(df["category"] == cat_num)[0])
        if indices:
            categories[cat_name] = indices
    
    # Also capture any other categories not in the mapping
    unique_categories = df["category"].unique()
    for cat_num in unique_categories:
        if cat_num not in category_mapping:
            cat_name = f'category_{int(cat_num)}'
            indices = list(np.where(df["category"] == cat_num)[0])
            if indices:
                categories[cat_name] = indices
    
    tag_data = LabelData(
        names=df["name"].tolist(),
        categories=categories
    )
    return tag_data

def load_tags_from_json(json_path: str) -> LabelData:
    """Load tags from JSON format
    
    Supports two formats:
    1. CL-Tagger format:
       {
           "0": {"tag": "tag_name", "category": "Rating|General|Character"},
           "1": {"tag": "another_tag", "category": "General"},
       }
    
    2. Camie-Tagger-v2 format:
       {
           "model_info": {...},
           "dataset_info": {
               "tag_mapping": {
                   "tag_to_idx": {
                       "year_2005": 0,
                       "tag_name": 1,
                       ...
                   },
                   "tag_to_category": {
                       "year_2005": "year",
                       "tag_name": "general",
                       ...
                   }
               }
           }
       }
    """
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    names = []
    
    # Check if this is camie-tagger-v2 format (has model_info and dataset_info)
    if "model_info" in data and "dataset_info" in data:
        # Camie-Tagger-v2 format
        dataset_info = data.get("dataset_info", {})
        tag_mapping = dataset_info.get("tag_mapping", {})
        tag_to_idx = tag_mapping.get("tag_to_idx", {})
        tag_to_category = tag_mapping.get("tag_to_category", {})
        
        # Build names list from tag_to_idx
        for tag_name, idx in tag_to_idx.items():
            while len(names) <= idx:
                names.append("")
            names[idx] = tag_name
        
        # Build categories dict dynamically from tag_to_category
        categories = {}
        for tag_name, category in tag_to_category.items():
            if tag_name in tag_to_idx:
                idx = tag_to_idx[tag_name]
                category_lower = category.lower()
                
                # Add to categories dict
                if category_lower not in categories:
                    categories[category_lower] = []
                categories[category_lower].append(idx)
    
    else:
        # CL-Tagger format: direct mapping {"0": {"tag": ..., "category": ...}, ...}
        tag_mapping = data
        categories = {}
        
        # Sort by numeric key to maintain order
        for idx_str in sorted(tag_mapping.keys(), key=lambda x: int(x) if x.isdigit() else float('inf')):
            if not idx_str.isdigit():
                continue
            
            idx = int(idx_str)
            entry = tag_mapping[idx_str]
            tag_name = entry.get("tag", "")
            category = entry.get("category", "").lower()
            
            # Ensure names list is long enough
            while len(names) <= idx:
                names.append("")
            names[idx] = tag_name
            
            # Add to categories dict
            if category:
                if category not in categories:
                    categories[category] = []
                categories[category].append(idx)
    
    tag_data = LabelData(
        names=names,
        categories=categories
    )
    return tag_data

def load_model_and_tags(model_repo):
    model_config = MODELS[ACTIVE_MODEL]
    
    # Download model only (labels will be downloaded separately if needed)
    model_path = huggingface_hub.hf_hub_download(model_repo, model_config.model_file, subfolder=model_config.subfolder)
    
    # Load tag data only if a label file is configured
    tag_data = None
    if model_config.label_filename:
        csv_path = huggingface_hub.hf_hub_download(model_repo, model_config.label_filename, subfolder=model_config.subfolder)
        
        # Check if label file is JSON or CSV
        if csv_path.lower().endswith('.json'):
            print(f"Loading tags from JSON: {csv_path}")
            tag_data = load_tags_from_json(csv_path)
        else:
            print(f"Loading tags from CSV: {csv_path}")
            tag_data = load_tags_from_csv(csv_path)
    else:
        print("No label file configured for this model")
    
    # CUDA/CPU check and reporting
    cuda_available = False
    try:
        if torch.cuda.is_available():
            print("\n\033[92mCUDA detected! Using GPU acceleration\033[0m")
            cuda_available = True
        else:
            print("\n\033[93mCUDA not available - falling back to CPU\033[0m")
            cuda_available = False
    except ImportError:
        print("\n\033[91mPyTorch not installed - CPU only mode\033[0m")
        cuda_available = False

    sess_options = rt.SessionOptions()
    sess_options.log_severity_level = 2
    providers = ['CUDAExecutionProvider', 'CPUExecutionProvider'] if cuda_available else ['CPUExecutionProvider']
    model = rt.InferenceSession(model_path,
                              providers=providers,
                              sess_options=sess_options)
    print(f"Initialized with: {model.get_providers()}")
    
    # Debug: Print model input info
    input_info = model.get_inputs()[0]
    print(f"\nModel Input Info:")
    print(f"  Name: {input_info.name}")
    print(f"  Shape: {input_info.shape}")
    print(f"  Type: {input_info.type}")

    return model, tag_data, model_config.target_size, model_config.input_format

# Gather all tags as per user settings
def process_predictions_with_thresholds(preds, tag_data, character_thresh, general_thresh, hide_rating_tags, character_tags_first):
    """
    Process model predictions and extract tags based on thresholds.
    
    Returns:
        Dictionary with category names as keys and sorted tag lists as values
    """
    # Extract prediction scores
    scores = preds.flatten()
    
    # Handle case where tag_data is None (models without tag hierarchy)
    if tag_data is None:
        # Return tags as strings with indices above general_thresh
        return {
            'general': sorted([str(i) for i, score in enumerate(scores) if score >= general_thresh])
        }
    
    # Process all categories dynamically
    categorized_tags = {}
    
    for category_name, indices in tag_data.categories.items():
        # Special handling for specific categories
        if category_name == 'rating' and hide_rating_tags:
            continue  # Skip rating tags if hidden
        
        # Determine threshold for this category
        if category_name == 'character':
            threshold = character_thresh
        else:
            threshold = general_thresh
        
        # Extract tags for this category
        tags = [tag_data.names[i] for i in indices if scores[i] >= threshold]
        if tags:
            categorized_tags[category_name] = tags
    
    # Ensure all categories exist in output
    for category_name in tag_data.categories.keys():
        if category_name not in categorized_tags:
            if not (category_name == 'rating' and hide_rating_tags):
                categorized_tags[category_name] = []
    
    return categorized_tags

def extract_tags_from_image(
    image_path: str,
    model,
    tag_data,
    target_size: int,
    input_format: str,
    general_thresh: float = 0.35,
    character_thresh: float = 0.85,
    hide_rating_tags: bool = True,
    character_tags_first: bool = False,
    remove_separator: bool = False
) -> dict[str, list[str]]:
    """
    Extract tags from an image and return them organized by category.
    
    Args:
        image_path: Path to the image file
        model: ONNX Runtime inference session
        tag_data: LabelData object with tag information
        target_size: Target image size for model input
        input_format: Input format ("NHWC" or "NCHW")
        general_thresh: Threshold for general tags
        character_thresh: Threshold for character tags
        hide_rating_tags: Whether to exclude rating tags
        character_tags_first: Order tags with characters first
        remove_separator: Replace underscores with spaces in tag names
    
    Returns:
        Dictionary with keys 'general', 'character', 'rating' containing sorted tag lists
    """
    from PIL import Image
    
    # Open and process image
    with Image.open(image_path) as image:
        processed_image = prepare_image(image, target_size, input_format)
        
        if processed_image is None:
            raise ValueError(f"Image preprocessing failed for {image_path}")
        
        # Run inference
        preds = model.run(None, {model.get_inputs()[0].name: processed_image})[0]
    
    # Process predictions to get categorized tags (now returns dict)
    categorized_tags = process_predictions_with_thresholds(
        preds,
        tag_data,
        character_thresh,
        general_thresh,
        hide_rating_tags,
        character_tags_first
    )
    
    # Apply separator removal if requested
    if remove_separator:
        categorized_tags = {
            cat: [tag.replace("_", " ") for tag in tags]
            for cat, tags in categorized_tags.items()
        }
    
    # Sort each category alphabetically
    for category in categorized_tags:
        categorized_tags[category].sort()
    
    return categorized_tags

# Check whether image extensions are set correctly and filter out unsupported ones
def validate_file_format(file_path: str, output_to) -> tuple:
   
    ext = os.path.splitext(file_path)[1].lower().lstrip('.')
    
    if ext not in type_map:
        return (False, "", file_path)
    
    if output_to == "Metadata" and ext == "bmp":
        msg = "BMP metadata not supported"
        return (False, msg, file_path)

    return (True, None, file_path)

# MAIN
def tag_images(image_folder, model=None, recursive=True, general_thresh=0.35, character_thresh=0.85, hide_rating_tags=True, character_tags_first=False, remove_separator=False, overwrite_tags=False, hierarchical_prefix="st", output_to="Metadata"):
    if not image_folder:
        return "Error: Please provide a directory.", "", ""
    
    # Use provided model or fall back to ACTIVE_MODEL
    active_model = model if model else ACTIVE_MODEL
    
    if active_model not in MODELS:
        error_message = f"Error: Unknown model '{active_model}'. Available models: {', '.join(MODELS.keys())}"
        print(error_message)
        return error_message, "", ""
    
    print(f"Starting processing {image_folder}")
    print(f"Using model: {active_model}")

    if output_to == "Text":
        os.makedirs(output_path, exist_ok=True)
    
    # Get model from cache (will load if not cached)
    model_instance, tag_data, target_size, input_format = model_cache.get(active_model)

    # Process each image in the folder
    processed_files = []
    skipped_files = []

    def normalize_tags(tags):
        if isinstance(tags, list):
            return [str(t).strip() for t in tags if t]
        if isinstance(tags, str):
            return [t.strip() for t in tags.split(",") if t.strip()]
        return []

    def update_metadata(image_path, final_tags, overwrite_tags):
        try:
            with ExifToolHelper(encoding="utf-8") as et:
                existing = et.get_tags([image_path], ["IPTC:Keywords", "XMP:Subject"])[0]
                
                iptc_list = normalize_tags(existing.get("IPTC:Keywords"))
                xmp_list = normalize_tags(existing.get("XMP:Subject"))

                if not overwrite_tags:
                    combined_tags = final_tags + iptc_list + xmp_list
                else:
                    combined_tags = final_tags

                # Remove duplicates while preserving order
                all_tags = list(dict.fromkeys(combined_tags))

                et.set_tags(
                    [image_path],
                    tags={
                        "IPTC:Keywords": all_tags,
                        "XMP:Subject": all_tags
                    },
                    params=["-P", "-overwrite_original"]
                )
            print(f"Successfully added tags to {image_path}")
        except FileNotFoundError:
            print(f"ERROR: ExifTool not found. Please install exiftool.")
            raise
        except PermissionError:
            print(f"ERROR: Permission denied for {image_path}")
            import traceback
            traceback.print_exc()
        except Exception as e:
            import traceback
            print(f"ERROR processing metadata for {image_path}: {str(e)}")
            traceback.print_exc()

    def process_image_file(image_path, image_folder, output_to, remove_separator, final_tags, hierarchical_prefix, overwrite_tags):
        relative_path = os.path.relpath(image_path, image_folder)

        if output_to == "Metadata":
            if remove_separator:
                final_tags = [tag.replace("_", " ") for tag in final_tags]
            update_metadata(image_path, final_tags, overwrite_tags)
        
        if output_to == "Text":
            # Determine the caption file path
            caption_dir = os.path.join(output_path, os.path.dirname(relative_path))
            os.makedirs(caption_dir, exist_ok=True)
            caption_file_path = os.path.join(caption_dir, f"{os.path.splitext(os.path.basename(image_path))[0]}.txt")
    
            final_tags_str = ", ".join(final_tags)
            if remove_separator:
                final_tags_str = final_tags_str.replace("_", " ")
    
            try:
                with open(caption_file_path, 'w', encoding='utf-8') as f:
                    f.write(final_tags_str)
                    print(f"Successfully processed {caption_file_path}")
            except PermissionError:
                print(f"ERROR: Permission denied writing to {caption_file_path}")
                import traceback
                traceback.print_exc()
            except Exception as e:
                import traceback
                print(f"ERROR writing caption file {caption_file_path}: {str(e)}")
                traceback.print_exc()
        if output_to == "XMP":
            try:
                sidecar_files = XMPHandler.get_xmp_sidecars_for_image(image_path)
                if len(sidecar_files) == 0:
                    sidecar_files = [XMPHandler.create_xmp_sidecar(image_path, False)]
                
                for current_file in sidecar_files:
                    handler = XMPHandler(current_file)
                    for tag in final_tags:
                        if remove_separator:
                            tag = tag.replace("_", " ")
                        handler.add_hierarchical_subject(f"{hierarchical_prefix}|{tag}")
                    handler.save()
                    
            except Exception as e:
                import traceback
                print(f"ERROR processing XMP for {image_path}: {str(e)}")
                traceback.print_exc()

    # Yield image paths with validated file formats
    def get_image_paths(img_folder: str, recurse: bool) -> Iterator[str]:  
        if recurse:
            for root, dirs, files in os.walk(img_folder):
                # Skip directories starting with a dot (e.g., .git, .vscode)
                dirs[:] = [d for d in dirs if not d.startswith('.')]
                
                for file in files:
                    # Skip files starting with a dot (hidden files)
                    if file.startswith('.'):
                        continue
                    
                    file_path = os.path.join(root, file)
                    if os.path.isfile(file_path):
                        valid, msg, file_path = validate_file_format(file_path, output_to)
                        if not valid:
                            with lock:
                                skipped_files.append(os.path.basename(file_path))
                                if len(skipped_files) % 100 == 0:
                                    print(".", end="", flush=True)
                            continue
                        yield file_path
        else:
            for file in os.listdir(img_folder):
                # Skip files starting with a dot (hidden files)
                if file.startswith('.'):
                    continue
                
                file_path = os.path.join(img_folder, file)
                if os.path.isfile(file_path):   
                    valid, msg, file_path = validate_file_format(file_path, output_to)
                    if not valid:
                        with lock:
                            skipped_files.append(os.path.basename(file_path))
                            if len(skipped_files) % 100 == 0:
                                print(".", end="", flush=True)
                        continue
                    yield file_path

    # Lock to protect shared lists when using threads
    lock = threading.Lock()

    def run_inference_with_timeout(processed_image, timeout=60):
        """Run model inference with timeout protection"""
        result_container = []
        
        def _run_inference():
            try:
                result = model.run(None, {model.get_inputs()[0].name: processed_image})[0]
                result_container.append(result)
            except Exception as e:
                result_container.append(e)
        
        inference_thread = threading.Thread(target=_run_inference, daemon=True)
        inference_thread.start()
        inference_thread.join(timeout=timeout)
        
        if inference_thread.is_alive():
            raise TimeoutError(f"Model inference timed out after {timeout} seconds")
        
        if not result_container:
            raise RuntimeError("Inference failed without producing results")
        
        result = result_container[0]
        if isinstance(result, Exception):
            raise result
        
        return result

    def do_image_file(image_path,image_folder, output_to, remove_separator, hierarchical_prefix, overwrite_tags):
            try:
                # Check file size before processing
                file_size = os.path.getsize(image_path)
                if file_size < MIN_FILE_SIZE_BYTES:
                    print(f"Skipping {image_path}: File size too small ({file_size} bytes)")
                    if ui:
                        with lock:
                            skipped_files.append(os.path.basename(image_path))
                    return
                
                if overwrite_tags == False:
                    if output_to == "Text":
                        caption_dir = os.path.join(output_path, os.path.relpath(os.path.dirname(image_path), image_folder))
                        caption_file_path = os.path.join(caption_dir, f"{os.path.splitext(os.path.basename(image_path))[0]}.txt")
                        if os.path.exists(caption_file_path):
                            if ui:
                                with lock:
                                    skipped_files.append(os.path.basename(image_path))
                                    if len(skipped_files) % 100 == 0:
                                        print(".", end="", flush=True)
                            return
                
                print(f"Processing {image_path}...")
                
                # Extract tags using the new method
                tags_hierarchical = extract_tags_from_image(
                    image_path=image_path,
                    model=model_instance,
                    tag_data=tag_data,
                    target_size=target_size,
                    input_format=input_format,
                    general_thresh=general_thresh,
                    character_thresh=character_thresh,
                    hide_rating_tags=hide_rating_tags,
                    character_tags_first=character_tags_first,
                    remove_separator=remove_separator
                )
                
                # Flatten tags for storage (preserve all tags in order)
                final_tags = tags_hierarchical["general"] + tags_hierarchical["character"] + tags_hierarchical["rating"]

                process_image_file(image_path, image_folder, output_to, remove_separator, final_tags, hierarchical_prefix, overwrite_tags)

                if ui:
                    base = os.path.basename(image_path)
                    with lock:
                        if base not in skipped_files:
                            processed_files.append(base)
            except TimeoutError as e:
                print(f"TIMEOUT: {image_path} took too long to process: {str(e)}")
                print("This image may be corrupted or extremely complex. Skipping...")
                if ui:
                    with lock:
                        skipped_files.append(os.path.basename(image_path))
            except Exception as e:
                import traceback
                print(f"ERROR processing {image_path}: {str(e)}")
                print("Full traceback:")
                traceback.print_exc()
                if ui:
                    with lock:
                        skipped_files.append(os.path.basename(image_path))
    # main methode
    try:
        # Use a thread pool to process images in parallel
        with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKER_THREADS) as executor:
            futures = []
            for image_path in get_image_paths(image_folder, recursive):
                futures.append(
                    executor.submit(
                        do_image_file,
                        image_path,
                        image_folder,
                        output_to,
                        remove_separator,
                        hierarchical_prefix,
                        overwrite_tags,
                    )
                )

            # Collect results and report any worker exceptions
            for fut in concurrent.futures.as_completed(futures):
                try:
                    fut.result()
                except Exception as e:
                    import traceback
                    print(f"ERROR in worker thread: {str(e)}")
                    traceback.print_exc()
    except FileNotFoundError:
        error_message = f"Error: The specified directory does not exist."
        print(error_message)
        return error_message, "", ""
    
    status_message = f"DONE -- Processed files: {len(processed_files)} -- Skipped files: {len(skipped_files)} -- See console for more details"
    print("\033[92mDONE\033[0m")
    return status_message, "\n".join(processed_files), "\n".join(skipped_files)

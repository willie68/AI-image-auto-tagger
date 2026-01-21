import os
import gradio as gr
import numpy as np
import csv
import sys
import json
import pandas as pd
import torch
import onnxruntime as rt
from PIL import Image, ImageFile

import threading
import concurrent.futures
import huggingface_hub
from exiftool import ExifToolHelper
from xmphandler import XMPHandler
from typing import Iterator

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

# Model configuration
class ModelConfig:
    """Configuration for an image tagging model"""
    def __init__(self, name: str, repo: str, label_filename: str, subfolder: str, target_size: int, input_format: str):
        self.name = name
        self.repo = repo
        self.label_filename = label_filename
        self.subfolder = subfolder
        self.target_size = target_size
        self.input_format = input_format

# Available models
MODELS = {
    "wd-v3": ModelConfig(
        name="SmilingWolf/wd-vit-tagger-v3",
        repo="SmilingWolf/wd-vit-tagger-v3",
        label_filename="selected_tags.csv",
        subfolder="",
        target_size=448,
        input_format="NHWC"
    ),
    "cl-tagger": ModelConfig(
        name="cella110n/cl_tagger",
        repo="cella110n/cl_tagger",
        label_filename="tag_mapping.json",
        subfolder="cl_tagger_1_02",
        target_size=448,
        input_format="NCHW"
    )
}

# Select active model - change this to switch between models
ACTIVE_MODEL = "cl-tagger"  # Options: "wd-v3" or "cl-tagger"
CURRENT_MODEL = MODELS[ACTIVE_MODEL]

# Convenience aliases for backward compatibility
VIT_MODEL_DSV3_REPO = CURRENT_MODEL.repo
LABEL_FILENAME = CURRENT_MODEL.label_filename
SUBFOLDER = CURRENT_MODEL.subfolder
TARGET_SIZE = CURRENT_MODEL.target_size
INPUT_FORMAT = CURRENT_MODEL.input_format
MODEL_FILENAME = "model.onnx"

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
def download_model(model_repo):
    csv_path = huggingface_hub.hf_hub_download(model_repo, LABEL_FILENAME, subfolder=SUBFOLDER)
    model_path = huggingface_hub.hf_hub_download(model_repo, MODEL_FILENAME, subfolder=SUBFOLDER)
    return csv_path, model_path

# Load model and labels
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

class LabelData:
    def __init__(self, names, rating, general, character):
        self.names = names
        self.rating = rating
        self.general = general
        self.character = character

def load_tags_from_csv(csv_path: str) -> LabelData:
    """Load tags from CSV format (selected_tags.csv)"""
    df = pd.read_csv(csv_path)
    tag_data = LabelData(
        names=df["name"].tolist(),
        rating=list(np.where(df["category"] == 9)[0]),
        general=list(np.where(df["category"] == 0)[0]),
        character=list(np.where(df["category"] == 4)[0]),
    )
    return tag_data

def load_tags_from_json(json_path: str) -> LabelData:
    """Load tags from JSON format (tag_mapping.json)
    
    Expected JSON structure:
    {
        "0": {"tag": "tag_name", "category": "Rating|General|Character"},
        "1": {"tag": "another_tag", "category": "General"},
        ...
    }
    """
    with open(json_path, 'r', encoding='utf-8') as f:
        tag_mapping = json.load(f)
    
    # Convert JSON structure to arrays indexed by position
    names = []
    rating_indices = []
    general_indices = []
    character_indices = []
    
    # Sort by numeric key to maintain order
    for idx_str in sorted(tag_mapping.keys(), key=lambda x: int(x)):
        idx = int(idx_str)
        entry = tag_mapping[idx_str]
        tag_name = entry.get("tag", "")
        category = entry.get("category", "").lower()
        
        # Ensure names list is long enough
        while len(names) <= idx:
            names.append("")
        names[idx] = tag_name
        
        # Categorize based on category field
        if category == "rating":
            rating_indices.append(idx)
        elif category == "character":
            character_indices.append(idx)
        else:  # "general" or any other category defaults to general
            general_indices.append(idx)
    
    tag_data = LabelData(
        names=names,
        rating=rating_indices,
        general=general_indices,
        character=character_indices,
    )
    return tag_data

def load_model_and_tags(model_repo):
    csv_path, model_path = download_model(model_repo)
    
    # Check if label file is JSON or CSV
    if csv_path.lower().endswith('.json'):
        print(f"Loading tags from JSON: {csv_path}")
        tag_data = load_tags_from_json(csv_path)
    else:
        print(f"Loading tags from CSV: {csv_path}")
        tag_data = load_tags_from_csv(csv_path)
    # CUDA/CPU check and reporting
    cuda_available = False
    try:
        import torch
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

    return model, tag_data, TARGET_SIZE, INPUT_FORMAT

# Gather all tags as per user settings
def process_predictions_with_thresholds(preds, tag_data, character_thresh, general_thresh, hide_rating_tags, character_tags_first):
    # Extract prediction scores
    scores = preds.flatten()
    
    # Filter and sort character and general tags based on thresholds / Filter dan pengurutan tag berdasarkan ambang batas
    character_tags = [tag_data.names[i] for i in tag_data.character if scores[i] >= character_thresh]
    general_tags = [tag_data.names[i] for i in tag_data.general if scores[i] >= general_thresh]
    
    # Optionally filter rating tags
    rating_tags = [] if hide_rating_tags else [tag_data.names[i] for i in tag_data.rating]

    # Sort tags based on user preference / Mengurutkan tags berdasarkan keinginan pengguna
    final_tags = character_tags + general_tags if character_tags_first else general_tags + character_tags
    final_tags += rating_tags  # Add rating tags at the end if not hidden

    return final_tags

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
def tag_images(image_folder, recursive=True, general_thresh=0.35, character_thresh=0.85, hide_rating_tags=True, character_tags_first=False, remove_separator=False, overwrite_tags=False, hierarchical_prefix= "st", output_to="Metadata"):
    if not image_folder:
        return "Error: Please provide a directory.", "", ""
    print(f"Starting processing {image_folder}")

    if output_to == "Text":
        os.makedirs(output_path, exist_ok=True)
    
    # Load model and tags
    model, tag_data, target_size, input_format = load_model_and_tags(VIT_MODEL_DSV3_REPO)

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
                        
                with Image.open(image_path) as image:
                    processed_image = prepare_image(image, target_size, input_format)
                    
                    # Validate processed image
                    if processed_image is None:
                        raise ValueError(f"Image preprocessing failed for {image_path}")
                    
                    # Validate shape based on input format
                    if input_format.upper() == "NCHW":
                        expected_shape = (1, 3, target_size, target_size)
                    else:
                        expected_shape = (1, target_size, target_size, 3)
                    
                    if processed_image.shape != expected_shape:
                        raise ValueError(f"Invalid image dimensions: {processed_image.shape}, expected {expected_shape}")
                    
                    # Run inference with timeout protection
                    preds = run_inference_with_timeout(processed_image, timeout=60)

                final_tags = process_predictions_with_thresholds(
                    preds, tag_data, character_thresh, general_thresh,
                    hide_rating_tags, character_tags_first
                )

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

iface = gr.Interface(
    fn=tag_images,
    inputs=[
        gr.Textbox(label="Enter the path to the image directory"),
        gr.Checkbox(label="Process subdirectories", value=True),
        gr.Slider(minimum=0, maximum=1, step=0.01, value=0.35, label="General tags threshold"),
        gr.Slider(minimum=0, maximum=1, step=0.01, value=0.85, label="Character tags threshold"),
        gr.Checkbox(label="Hide rating tags", value=True),
        gr.Checkbox(label="Character tags first"),
        gr.Checkbox(label="Remove separator", value=False),
        gr.Checkbox(label="Overwrite existing metadata tags", value=False),
        gr.Textbox(label="hierarchical prefix for XMP tags (e.g., 'st')", value="st"),
        gr.Radio(choices=["Text", "Metadata", "XMP"], value="XMP", label="Output to")
        
    ],
    outputs=[
        gr.Textbox(label="Status"),
        gr.Textbox(label="Processed Files"),
        gr.Textbox(label="Skipped Files")
    ],
    title="Image Captioning and Tagging with SmilingWolf/wd-vit-tagger-v3",
    description="This tool tags all images in the specified directory and saves to .txt files inside 'captions' directory or embeds metadata directly into image files (supported formats: JPG/JPEG (recommended), PNG, GIF, WEBP, BMP(not metadata)). Check 'Remove separator' to replace '_' with spaces in tags. Use Flag to generate a report which can be found in '.gradio' folder."
)

if __name__ == "__main__":
    ui = True
    iface.launch(inbrowser=True)

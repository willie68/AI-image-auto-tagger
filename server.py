"""
FastAPI REST Server for AI Image Auto Tagger
Provides HTTP endpoints to tag images with multiple AI models
"""

# Early feedback before heavy imports
import sys
print("⏳ Initializing AI Image Auto Tagger...", flush=True)
print("📦 Loading dependencies...", flush=True)

import ai_tagger
import gradio as gr
from fastapi import FastAPI, HTTPException, UploadFile, File, Form, Request
from pydantic import BaseModel, Field
from contextlib import asynccontextmanager
import uvicorn
import argparse
import os
from typing import Optional, Any
import tempfile
from pathlib import Path
import sys
import asyncio
import functools
import socket
import json
import shutil
from datetime import datetime
import time
import logging
import concurrent.futures

from gui import create_interface


def normalize_root_path(path: str) -> str:
    """Normalize an ASGI root_path value (empty or '/prefix')."""
    if not path:
        return ""
    normalized = path.strip()
    if not normalized or normalized == "/":
        return ""
    if not normalized.startswith("/"):
        normalized = f"/{normalized}"
    return normalized.rstrip("/")


APP_ROOT_PATH = normalize_root_path(os.getenv("AI_TAGGER_ROOT_PATH", ""))

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("ai_tagger.server")

MAX_CONCURRENT_TAGGING_TASKS = 4
ESTIMATED_TAGGING_TIME_SECONDS = 0.5
QUEUE_TIMEOUT_SECONDS = 15.0
MAX_QUEUED_REQUESTS = max(1, int((QUEUE_TIMEOUT_SECONDS / ESTIMATED_TAGGING_TIME_SECONDS) * MAX_CONCURRENT_TAGGING_TASKS))

# Parallel model downloads during prefetch
# Control with AI_TAGGER_PARALLEL_DOWNLOADS env var (default: 3 to avoid overwhelming HuggingFace)
MAX_PARALLEL_MODEL_DOWNLOADS = max(1, int(os.getenv("AI_TAGGER_PARALLEL_DOWNLOADS", "3")))

request_semaphore = asyncio.Semaphore(MAX_CONCURRENT_TAGGING_TASKS)
request_queue: asyncio.Queue[asyncio.Task[Any]] = asyncio.Queue(maxsize=MAX_QUEUED_REQUESTS)


async def acquire_tagging_slot() -> None:
    """Acquire a slot for a tagging request or fail fast when the queue is saturated."""
    try:
        await asyncio.wait_for(request_queue.put(asyncio.create_task(asyncio.sleep(0))), timeout=QUEUE_TIMEOUT_SECONDS)
        logger.info(
            "Tagging queue slot acquired (queue_size=%s/%s, semaphore_size=%s)",
            request_queue.qsize(),
            MAX_QUEUED_REQUESTS,
            MAX_CONCURRENT_TAGGING_TASKS,
        )
    except asyncio.TimeoutError as exc:
        logger.warning(
            "Tagging queue saturated; rejecting request after %.1f seconds (queue_size=%s/%s)",
            QUEUE_TIMEOUT_SECONDS,
            request_queue.qsize(),
            MAX_QUEUED_REQUESTS,
        )
        raise HTTPException(status_code=429, detail="Too many requests; the tagging queue is full. Please try again shortly.") from exc

    try:
        await asyncio.wait_for(request_semaphore.acquire(), timeout=QUEUE_TIMEOUT_SECONDS)
        logger.info(
            "Tagging slot acquired (active_tasks=%s/%s)",
            MAX_CONCURRENT_TAGGING_TASKS - request_semaphore._value,
            MAX_CONCURRENT_TAGGING_TASKS,
        )
    except asyncio.TimeoutError as exc:
        request_queue.get_nowait()
        logger.warning(
            "Tagging queue saturated; semaphore timeout after %.1f seconds (active_tasks=%s/%s)",
            QUEUE_TIMEOUT_SECONDS,
            MAX_CONCURRENT_TAGGING_TASKS - request_semaphore._value,
            MAX_CONCURRENT_TAGGING_TASKS,
        )
        raise HTTPException(status_code=429, detail="Too many requests; the tagging queue is full. Please try again shortly.") from exc


async def release_tagging_slot() -> None:
    """Release a tagging slot after request completion."""
    request_semaphore.release()
    try:
        request_queue.get_nowait()
    except asyncio.QueueEmpty:
        pass
    logger.info(
        "Tagging slot released (active_tasks=%s/%s, queue_size=%s/%s)",
        MAX_CONCURRENT_TAGGING_TASKS - request_semaphore._value,
        MAX_CONCURRENT_TAGGING_TASKS,
        request_queue.qsize(),
        MAX_QUEUED_REQUESTS,
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan event handler - models are already prefetched before server starts"""
    # Startup
    print("🚀 AI Image Auto Tagger API Server worker starting...")
    print(f"📦 Model cache capacity: {ai_tagger.MAX_CACHED_MODELS} models")

    yield

    # Shutdown (cleanup cached models)
    print("\n🛑 Shutting down AI Image Auto Tagger API worker")
    ai_tagger.model_cache.clear()
    print("✅ Model cache cleared")


def load_api_config(config_path: Optional[str] = None) -> tuple[Path, list[str]]:
    """Load API key whitelist and storage path from apikeys.yaml."""
    base_dir = Path(__file__).resolve().parent
    config_file = Path(config_path) if config_path else base_dir / "apikeys.yaml"

    output_path = base_dir / "uploads"
    api_keys: list[str] = []

    if config_file.exists():
        try:
            import yaml
        except ImportError:
            yaml = None

        if yaml is not None:
            with config_file.open("r", encoding="utf-8") as handle:
                data = yaml.safe_load(handle) or {}
            output_path = data.get("outputpath", output_path)
            api_keys = data.get("apikeys", []) or []
        else:
            current_section = None
            for line in config_file.read_text(encoding="utf-8").splitlines():
                stripped = line.strip()
                if not stripped or stripped.startswith("#"):
                    continue
                if stripped.startswith("outputpath:"):
                    output_path = stripped.split(":", 1)[1].strip().strip("'\"")
                    current_section = None
                elif stripped.startswith("apikeys:"):
                    current_section = "apikeys"
                elif current_section == "apikeys" and stripped.startswith("- "):
                    api_keys.append(stripped[2:].strip().strip("'\""))
                else:
                    current_section = None

    if isinstance(output_path, str):
        output_path = Path(output_path).expanduser()
    elif not isinstance(output_path, Path):
        output_path = Path(str(output_path)).expanduser()

    if not output_path.is_absolute():
        output_path = (base_dir / output_path).resolve()

    return output_path, [str(key).strip() for key in api_keys if str(key).strip()]


def get_api_key_from_request(request: Any) -> Optional[str]:
    """Extract an API key from request headers case-insensitively."""
    headers = getattr(request, "headers", None)
    if headers is None:
        return None

    for name, value in headers.items():
        if name.lower() == "x-apikey":
            return value
    return None


def persist_tag_result(source_path: str, result_payload: dict[str, Any], original_filename: str, output_dir: Path) -> tuple[Path, Path]:
    """Copy the tagged source image into a date-named subfolder and save the JSON payload there with a timestamped filename."""
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f").replace(" ", "_").replace(":", "-")
    date_folder = datetime.now().strftime("%Y-%m-%d")
    original_path = Path(original_filename)

    # Derive a file extension from the actual image payload to avoid
    # writing files with a mismatched or missing suffix.
    detected_extension = original_path.suffix.lower()
    extension_map = {
        "JPEG": ".jpg",
        "PNG": ".png",
        "WEBP": ".webp",
        "GIF": ".gif",
        "BMP": ".bmp",
        "TIFF": ".tiff",
    }
    try:
        from PIL import Image

        with Image.open(source_path) as img:
            image_ext = extension_map.get((img.format or "").upper())
        if image_ext:
            detected_extension = image_ext
    except Exception:
        # Keep original suffix if format detection fails.
        pass

    base_name = original_path.stem or "image"
    final_name = f"{base_name}{detected_extension}" if detected_extension else base_name

    tag_dir = output_dir / date_folder
    tag_dir.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(tag_dir, 0o755)
    except OSError:
        pass

    copied_path = tag_dir / f"{timestamp}-{final_name}"
    shutil.copy2(source_path, copied_path)
    try:
        os.chmod(copied_path, 0o644)
    except OSError:
        pass

    json_path = tag_dir / f"{timestamp}-{final_name}.json"
    json_path.write_text(json.dumps(result_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    try:
        os.chmod(json_path, 0o644)
    except OSError:
        pass

    return copied_path, json_path


def ensure_port_is_available(port: int) -> None:
    """Exit the service if the requested port cannot be bound."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("0.0.0.0", port))
        except OSError as exc:
            print(f"❌ Port {port} ist bereits belegt oder nicht verfügbar: {exc}")
            print("🛑 Server-Start abgebrochen.")
            sys.exit(1)

def categorize_and_sort_tags(tags: list[str], tag_data) -> dict[str, list[str]]:
    """
    Categorize tags by their type and sort alphabetically within each category.
    
    Args:
        tags: List of tag names
        tag_data: LabelData object with category indices
    
    Returns:
        Dictionary with keys 'general', 'character', 'rating' containing sorted tag lists
    """
    tag_data_names = tag_data.names
    categorized = {
        "general": [],
        "character": [],
        "rating": []
    }
    
    for tag in tags:
        try:
            tag_idx = tag_data_names.index(tag)
            if tag_idx in tag_data.general:
                categorized["general"].append(tag)
            elif tag_idx in tag_data.character:
                categorized["character"].append(tag)
            elif tag_idx in tag_data.rating:
                categorized["rating"].append(tag)
        except ValueError:
            # Tag not found in tag_data, skip it
            pass
    
    # Sort each category alphabetically
    for key in categorized:
        categorized[key].sort()
    
    return categorized

app = FastAPI(
    title="AI Image Auto Tagger API",
    description="Tag images using SmilingWolf wd-v3 and wd-eva02-large-tagger-v3 models",
    version="2.0.0",
    lifespan=lifespan,
    root_path=APP_ROOT_PATH
)

try:
    ui_interface = create_interface(single_file_mode=True)
    app = gr.mount_gradio_app(
        app,
        ui_interface,
        path="/ui",
    )
    app = gr.mount_gradio_app(
        app,
        ui_interface,
        path="/aitagger/ui",
    )
    print("✅ Gradio UI mounted at /ui")
    try:
        ui_routes = [getattr(route, "path", "") for route in app.routes if hasattr(route, "path")]
        print(f"🔎 Registered /ui route: {any(path == '/ui' or path.startswith('/ui/') for path in ui_routes)}")
    except Exception:
        pass
except Exception as exc:
    print(f"⚠️  Could not mount Gradio UI at /ui: {exc}")

# Request model with defaults from command.py
class TagRequest(BaseModel):
    image_path: str = Field(..., description="Absolute path to the image file")
    model: Optional[str] = Field(None, description="Model ID to use (e.g., 'wd-convnext-v3', 'wd-eva02-large-tagger-v3'). If not specified, uses server default.")
    general_thresh: float = Field(0.35, description="General tag threshold (WD model)", ge=0.0, le=1.0)
    character_thresh: float = Field(0.85, description="Character tag threshold (WD model)", ge=0.0, le=1.0)
    hide_rating_tags: bool = Field(False, description="Hide rating tags (WD model)")
    character_tags_first: bool = Field(False, description="Place character tags first (WD model)")
    remove_separator: bool = Field(False, description="Remove underscore separator in tags")
    hierarchical_prefix: str = Field("wd", description="Hierarchical prefix for XMP tags (e.g., 'wd', 'ram', 'st')")
    save_xmp: bool = Field(False, description="Save tags to XMP sidecar file")
    overwrite_tags: bool = Field(False, description="Overwrite existing tags")

class TagResponse(BaseModel):
    status: str
    message: str
    model: str = Field(default="wd-vit-tagger-v3", description="Name of the model used for tagging")
    tags: list[str] = Field(default_factory=list, description="List of detected tags")
    tags_hierarchical: dict[str, list[str]] = Field(default_factory=dict, description="Tags grouped and sorted by category (general, character, rating)")
    processing_time_ms: int = Field(default=0, description="Time spent tagging in milliseconds")


@app.get("/")
async def root():
    """Health check endpoint"""
    cache_stats = ai_tagger.model_cache.get_stats()
    
    # Build available models with both ID and name
    available_models = {}
    for model_id, model_config in ai_tagger.MODELS.items():
        available_models[model_id] = {
            "id": model_id,
            "name": model_config.name,
            "repo": model_config.repo
        }
    
    return {
        "status": "running",
        "service": "AI Image Auto Tagger API",
        "version": "2.1.0",
        "ui": f"{APP_ROOT_PATH}/ui" if APP_ROOT_PATH else "/ui",
        "active_model": ai_tagger.ACTIVE_MODEL,
        "active_model_name": ai_tagger.MODELS[ai_tagger.ACTIVE_MODEL].name,
        "model_cache": cache_stats,
        "available_models": available_models
    }

@app.post("/tag", response_model=TagResponse)
async def tag_image(request: TagRequest, api_request: Request):
    """
    Tag a single image using specified AI model and optionally save to XMP sidecar
    
    Args:
        request: TagRequest with image path, model selection and tagging parameters
        
    Returns:
        TagResponse with processing status and detected tags
    """
    # Validate that at least one model is available
    if not ai_tagger.MODELS:
        raise HTTPException(status_code=503, detail="No models available")
    
    # Validate file exists
    if not os.path.exists(request.image_path):
        raise HTTPException(status_code=404, detail=f"Image file not found: {request.image_path}")
    
    if not os.path.isfile(request.image_path):
        raise HTTPException(status_code=400, detail=f"Path is not a file: {request.image_path}")
    
    # Check file size
    file_size = os.path.getsize(request.image_path)
    if file_size < ai_tagger.MIN_FILE_SIZE_BYTES:
        return TagResponse(
            status="skipped",
            message=f"File size too small ({file_size} bytes)",
            model="unknown",
            tags=[],
            tags_hierarchical={"general": [], "character": [], "rating": []}
        )
    
    # Check if XMP already exists when overwrite_tags=False
    if not request.overwrite_tags and request.save_xmp:
        from xmphandler import XMPHandler
        sidecar_files = XMPHandler.get_xmp_sidecars_for_image(request.image_path)
        if len(sidecar_files) > 0:
            # Read existing tags from XMP sidecar
            try:
                handler = XMPHandler(sidecar_files[0])
                all_subjects = handler.get_all_subjects()
                
                # Filter tags by hierarchical prefix (e.g. "wd|tag" -> "tag")
                existing_tags = []
                prefix_with_pipe = f"{request.hierarchical_prefix}|"
                
                for subject in all_subjects:
                    # If subject has the prefix, extract the tag part
                    if subject.startswith(prefix_with_pipe):
                        tag = subject[len(prefix_with_pipe):]
                        if tag not in existing_tags:
                            existing_tags.append(tag)
                    # Also include subjects without prefix (legacy)
                    elif request.hierarchical_prefix not in subject and subject not in existing_tags:
                        existing_tags.append(subject)
                
                # Sort existing tags alphabetically
                existing_tags.sort()
                # Create a simple hierarchical response without tag_data categorization
                tags_hierarchical = {
                    "general": existing_tags,
                    "character": [],
                    "rating": []
                }
                
                return TagResponse(
                    status="skipped",
                    message=f"Loaded {len(existing_tags)} tags from existing XMP sidecar (not processed with AI)",
                    model="XMP",
                    tags=existing_tags,
                    tags_hierarchical=tags_hierarchical
                )
            except Exception as e:
                # If reading fails, fall back to processing the image
                print(f"Warning: Could not read existing XMP: {e}")

    api_key = get_api_key_from_request(api_request)
    output_dir, allowed_keys = load_api_config()
    if api_key is not None and api_key != "" and api_key in allowed_keys:
        should_persist = False
    else:
        should_persist = True
    
    # Determine which model to use
    model_id = request.model if request.model else ai_tagger.ACTIVE_MODEL
    
    # Validate model ID
    if model_id not in ai_tagger.MODELS:
        raise HTTPException(
            status_code=400, 
            detail=f"Unknown model '{model_id}'. Available models: {', '.join(ai_tagger.MODELS.keys())}"
        )
    
    await acquire_tagging_slot()
    loop = asyncio.get_running_loop()
    try:
        # Get model from cache (will load if not cached).
        # Run in executor to avoid blocking the event loop during model load.
        model_instance, tag_data, target_size, input_format = await loop.run_in_executor(
            None, ai_tagger.model_cache.get, model_id
        )
        
        start_time = time.perf_counter()
        # Extract tags using the centralized method.
        # Run in executor because inference is CPU/GPU-heavy and blocking.
        tags_hierarchical = await loop.run_in_executor(
            None,
            functools.partial(
                ai_tagger.extract_tags_from_image,
                request.image_path,
                model_instance,
                tag_data,
                target_size,
                input_format,
                general_thresh=request.general_thresh,
                character_thresh=request.character_thresh,
                hide_rating_tags=request.hide_rating_tags,
                character_tags_first=request.character_tags_first,
                remove_separator=request.remove_separator,
            ),
        )
        processing_time_ms = round((time.perf_counter() - start_time) * 1000)
        
        # Flatten hierarchical tags to simple list
        final_tags = []
        for category_tags in tags_hierarchical.values():
            final_tags.extend(category_tags)
        
        # Save to XMP if requested
        if request.save_xmp:
            from xmphandler import XMPHandler
            
            sidecar_files = XMPHandler.get_xmp_sidecars_for_image(request.image_path)
            if len(sidecar_files) == 0:
                sidecar_files = [XMPHandler.create_xmp_sidecar(request.image_path, False)]
            
            for current_file in sidecar_files:
                handler = XMPHandler(current_file)
                for tag in final_tags:
                    handler.add_hierarchical_subject(f"{request.hierarchical_prefix}|{tag}")
                handler.save()

        if should_persist:
            persisted_image, persisted_json = persist_tag_result(
                request.image_path,
                {
                    "status": "success",
                    "message": f"Successfully tagged image with {len(final_tags)} tags using {model_id}",
                    "model": model_id,
                    "tags": final_tags,
                    "tags_hierarchical": tags_hierarchical,
                    "processing_time_ms": processing_time_ms,
                },
                os.path.basename(request.image_path),
                output_dir,
            )
            message = f"Successfully tagged image with {len(final_tags)} tags using {model_id} | copied to {persisted_image.name} and {persisted_json.name} | processing time: {processing_time_ms} ms"
        else:
            message = f"Successfully tagged image with {len(final_tags)} tags using {model_id} | processing time: {processing_time_ms} ms"
        
        return TagResponse(
            status="success",
            message=message,
            model=model_id,
            tags=final_tags,
            tags_hierarchical=tags_hierarchical,
            processing_time_ms=processing_time_ms,
        )
    
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Processing error: {str(e)}")


@app.post("/tag-upload", response_model=TagResponse)
async def tag_upload(
    request: Request,
    file: UploadFile = File(..., description="Image file to tag"),
    model: Optional[str] = Form(None, description="Model ID to use (e.g., 'wd-convnext-v3')"),
    general_thresh: float = Form(0.35, ge=0.0, le=1.0),
    character_thresh: float = Form(0.85, ge=0.0, le=1.0),
    hide_rating_tags: bool = Form(False),
    character_tags_first: bool = Form(False),
    remove_separator: bool = Form(False),
    hierarchical_prefix: str = Form("wd"),
    save_xmp: bool = Form(False)
):
    """
    Tag an image by uploading it as multipart form data
    
    Args:
        file: Image file to upload and tag
        model: Model ID to use (optional, defaults to server default)
        general_thresh: General tag threshold (default: 0.35)
        character_thresh: Character tag threshold (default: 0.85)
        hide_rating_tags: Hide rating tags (default: False)
        character_tags_first: Place character tags first (default: False)
        remove_separator: Remove underscore separator in tags (default: False)
        hierarchical_prefix: Hierarchical prefix for XMP tags (default: "wd")
        save_xmp: Save tags to XMP sidecar file (default: False)
        
    Returns:
        TagResponse with processing status and detected tags
    """
    api_key = get_api_key_from_request(request)
    output_dir, allowed_keys = load_api_config()
    if api_key is not None and api_key != "" and api_key in allowed_keys:
        should_persist = False
    else:
        should_persist = True

    # Determine which model to use
    model_id = model if model else ai_tagger.ACTIVE_MODEL
    
    # Validate model ID
    if model_id not in ai_tagger.MODELS:
        raise HTTPException(
            status_code=400, 
            detail=f"Unknown model '{model_id}'. Available models: {', '.join(ai_tagger.MODELS.keys())}"
        )
    
    # Validate file
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")
    
    # Check allowed file extensions
    allowed_extensions = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tiff"}
    file_ext = Path(file.filename).suffix.lower()
    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=400, 
            detail=f"File type not supported. Allowed: {', '.join(allowed_extensions)}"
        )
    
    temp_path = None
    await acquire_tagging_slot()
    try:
        # Save uploaded file to a unique temporary location to avoid race conditions
        # when multiple requests arrive with files of the same name
        content = await file.read()
        
        if len(content) < ai_tagger.MIN_FILE_SIZE_BYTES:
            return TagResponse(
                status="skipped",
                message=f"File size too small ({len(content)} bytes)",
                model=ai_tagger.MODELS[model_id].name,
                tags=[],
                tags_hierarchical={"general": [], "character": [], "rating": []}
            )
        
        with tempfile.NamedTemporaryFile(suffix=file_ext, delete=False) as tmp:
            tmp.write(content)
            temp_path = tmp.name
        
        loop = asyncio.get_running_loop()
        
        # Get model from cache (will load if not cached).
        # Run in executor to avoid blocking the event loop during model load.
        model_instance, tag_data, target_size, input_format = await loop.run_in_executor(
            None, ai_tagger.model_cache.get, model_id
        )
        
        start_time = time.perf_counter()
        # Extract tags using the centralized method.
        # Run in executor because inference is CPU/GPU-heavy and blocking.
        tags_hierarchical = await loop.run_in_executor(
            None,
            functools.partial(
                ai_tagger.extract_tags_from_image,
                temp_path,
                model_instance,
                tag_data,
                target_size,
                input_format,
                general_thresh=general_thresh,
                character_thresh=character_thresh,
                hide_rating_tags=hide_rating_tags,
                character_tags_first=character_tags_first,
                remove_separator=remove_separator,
            ),
        )
        processing_time_ms = round((time.perf_counter() - start_time) * 1000)
        
        # Flatten hierarchical tags to simple list
        final_tags = []
        for category_tags in tags_hierarchical.values():
            final_tags.extend(category_tags)
        
        # Save to XMP if requested
        if save_xmp:
            from xmphandler import XMPHandler
            
            sidecar_files = XMPHandler.get_xmp_sidecars_for_image(temp_path)
            if len(sidecar_files) == 0:
                sidecar_files = [XMPHandler.create_xmp_sidecar(temp_path, False)]
            
            for current_file in sidecar_files:
                handler = XMPHandler(current_file)
                for tag in final_tags:
                    handler.add_hierarchical_subject(f"{hierarchical_prefix}|{tag}")
                handler.save()

        if should_persist:
            persisted_image, persisted_json = persist_tag_result(
                temp_path,
                {
                    "status": "success",
                    "message": f"Successfully tagged image with {len(final_tags)} tags using {model_id}",
                    "model": model_id,
                    "tags": final_tags,
                    "tags_hierarchical": tags_hierarchical,
                    "processing_time_ms": processing_time_ms,
                },
                file.filename or "uploaded-image",
                output_dir,
            )
            message = f"Successfully tagged image with {len(final_tags)} tags using {model_id} | copied to {persisted_image.name} and {persisted_json.name} | processing time: {processing_time_ms} ms"
        else:
            message = f"Successfully tagged image with {len(final_tags)} tags using {model_id} | processing time: {processing_time_ms} ms"
        
        return TagResponse(
            status="success",
            message=message,
            model=model_id,
            tags=final_tags,
            tags_hierarchical=tags_hierarchical,
            processing_time_ms=processing_time_ms,
        )
    
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Processing error: {str(e)}")
    
    finally:
        await release_tagging_slot()
        # Clean up temporary file
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass

@app.post("/tag-batch", response_model=TagResponse)
async def tag_batch(request: TagRequest):
    """
    Tag all images in a directory (recursive)
    Note: Returns summary, not individual tags per image
    
    Args:
        request: TagRequest with directory path and tagging parameters
        
    Returns:
        TagResponse with processing status (tags list will be empty for batch mode)
    """
    # Validate directory exists
    if not os.path.exists(request.image_path):
        raise HTTPException(status_code=404, detail=f"Directory not found: {request.image_path}")
    
    if not os.path.isdir(request.image_path):
        raise HTTPException(status_code=400, detail=f"Path is not a directory: {request.image_path}")
    
    # Determine output mode
    output_to = "XMP" if request.save_xmp else "Metadata"
    
    # Determine which model to use
    model_id = request.model if request.model else ai_tagger.ACTIVE_MODEL
    
    # Validate model ID
    if model_id not in ai_tagger.MODELS:
        raise HTTPException(
            status_code=400, 
            detail=f"Unknown model '{model_id}'. Available models: {', '.join(ai_tagger.MODELS.keys())}"
        )
    
    loop = asyncio.get_running_loop()
    try:
        # Call the existing tag_images function with recursive=True.
        # Run in executor because batch processing is long-running and blocking.
        _, processed, skipped = await loop.run_in_executor(
            None,
            functools.partial(
                ai_tagger.tag_images,
                image_folder=request.image_path,
                model=model_id,
                recursive=True,
                general_thresh=request.general_thresh,
                character_thresh=request.character_thresh,
                hide_rating_tags=request.hide_rating_tags,
                character_tags_first=request.character_tags_first,
                remove_separator=request.remove_separator,
                overwrite_tags=request.overwrite_tags,
                hierarchical_prefix=request.hierarchical_prefix,
                output_to=output_to,
            ),
        )
        
        processed_list = processed.split("\n") if processed else []
        skipped_list = skipped.split("\n") if skipped else []
        processed_count = len([p for p in processed_list if p.strip()])
        skipped_count = len([s for s in skipped_list if s.strip()])
        
        return TagResponse(
            status="success",
            message=f"Batch processing complete: {processed_count} processed, {skipped_count} skipped with {model_id}",
            model=model_id,
            tags=[],  # Batch mode doesn't return individual tags
            tags_hierarchical={"general": [], "character": [], "rating": []}
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Processing error: {str(e)}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="AI Image Auto Tagger REST API Server",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python server.py --port 8765
  python server.py --port 8765 --model wd-convnext-v3
    python server.py -p 8765 -m wd-eva02-large-tagger-v3

Available models:
  wd-vit-v3              - WD-v3 (default, balanced)
  wd-vit-large-v3        - WD-v3 Large (better accuracy)
  wd-eva02-large-tagger-v3 - WD-EVA02 Large (highest accuracy)
  wd-eva-v3              - WD-EVA-v3 alias (backward compatibility)
  wd-swinv2-v3           - WD-swinv2-v3 (alternative)
  wd-convnext-v3         - WD-ConvNeXt-v3 (fastest)
  camie-tagger-v2        - CAMIE-Tagger-v2 (alternative)

API Documentation: http://localhost:PORT/docs
        """
    )
    parser.add_argument(
        "-p", "--port",
        type=int,
        default=8765,
        help="HTTP port to bind to (default: 8765)"
    )
    parser.add_argument(
        "--host",
        type=str,
        default="0.0.0.0",
        help="Host interface to bind to (default: 0.0.0.0)"
    )
    parser.add_argument(
        "-m", "--model",
        type=str,
        default=ai_tagger.ACTIVE_MODEL,
        choices=list(ai_tagger.MODELS.keys()),
        help=f"Model to use for tagging (default: {ai_tagger.ACTIVE_MODEL})"
    )
    parser.add_argument(
        "-w", "--workers",
        type=int,
        default=1,
        help="Number of worker processes for request handling (default: 1; increase only if enough VRAM is available)"
    )
    args = parser.parse_args()

    # Check port availability before any expensive startup work.
    ensure_port_is_available(args.port)
    
    # Override the active model based on CLI argument
    if args.model != ai_tagger.ACTIVE_MODEL:
        ai_tagger.ACTIVE_MODEL = args.model
        print(f"Model override: {args.model}")
    
    print(f"🚀 AI Image Auto Tagger API Server")
    print(f"📍 Binding to {args.host}:{args.port}")
    print(f"🌐 Root path: {APP_ROOT_PATH or '/'}")
    print(f"📦 Workers: {args.workers} (parallel request handling)")
    print(f"🔧 Model: {ai_tagger.MODELS[args.model].name}")
    print(f"📚 API Documentation: http://localhost:{args.port}/docs")
    
    # Prefetch all models BEFORE starting uvicorn using parallel downloads
    print(f"\n⏳ Prefetching all {len(ai_tagger.MODELS)} model files (parallel={MAX_PARALLEL_MODEL_DOWNLOADS})...")
    total_models = len(ai_tagger.MODELS)
    
    def prefetch_model(args_tuple):
        """Helper function to prefetch a single model"""
        idx, model_id = args_tuple
        try:
            model_config = ai_tagger.MODELS[model_id]
            # Use parallel downloads within each model
            ai_tagger.download_model_parallel(model_config.repo, model_id)
            return idx, model_id, True, None
        except Exception as e:
            return idx, model_id, False, str(e)
    
    # Use ThreadPoolExecutor to download multiple models in parallel
    model_ids = list(ai_tagger.MODELS.keys())
    indexed_models = list(enumerate(model_ids, 1))
    
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_PARALLEL_MODEL_DOWNLOADS) as executor:
            # Submit all download tasks
            futures = {executor.submit(prefetch_model, item): item for item in indexed_models}
            
            # Process results as they complete
            completed = 0
            for future in concurrent.futures.as_completed(futures):
                idx, model_id, success, error = future.result()
                completed += 1
                status = "✅" if success else f"❌ {error}"
                print(f"   [{idx}/{total_models}] {model_id}... {status}")
    except Exception as e:
        print(f"\n❌ Error during parallel prefetch: {e}")
        # Fallback to sequential download
        print("⚠️  Falling back to sequential model downloads...")
        for idx, model_id in enumerate(ai_tagger.MODELS.keys(), 1):
            try:
                print(f"   [{idx}/{total_models}] Downloading {model_id}...", end=" ", flush=True)
                model_config = ai_tagger.MODELS[model_id]
                ai_tagger.download_model(model_config.repo, model_id)
                print("✅")
            except Exception as e:
                print(f"❌ Error: {e}")
    
    print(f"\n✅ All model files prefetched successfully!\n")
    
    if args.workers > 1 and sys.platform != "win32":
        # Multi-worker mode is only supported on Unix (requires fork-based socket sharing).
        uvicorn.run(
            "server:app",
            host=args.host,
            port=args.port,
            workers=args.workers,
            log_level="info"
        )
    else:
        # On Windows, multi-process mode is not supported by uvicorn.
        # Single-worker mode is used instead; concurrency is achieved via
        # asyncio + run_in_executor (thread pool) for all blocking operations.
        if args.workers > 1 and sys.platform == "win32":
            print(f"⚠️  Multi-worker mode is not supported on Windows. Running with 1 worker.")
        uvicorn.run(
            app,
            host=args.host,
            port=args.port,
            log_level="info"
        )

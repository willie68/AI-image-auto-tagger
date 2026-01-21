"""
FastAPI REST Server for AI Image Auto Tagger
Provides HTTP endpoints to tag images with wd-vit-tagger-v3 model
"""

import wdv3tagger
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from contextlib import asynccontextmanager
import uvicorn
import argparse
import os
from typing import Optional, Any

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

# Models loaded on startup
model_cache: dict[str, Any] = {
    "wd_model": None,
    "wd_tag_data": None,
    "wd_target_size": None,
    "input_format": "NHWC",
    "model_name": None
}

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan event handler - loads models on startup and cleans up on shutdown"""
    # Startup
    print("Loading AI models...")
    
    # Load WD-v3 model
    print("  Loading wd-vit-tagger-v3...")
    try:
        model, tag_data, target_size, input_format = wdv3tagger.load_model_and_tags(wdv3tagger.VIT_MODEL_DSV3_REPO)
        model_cache["wd_model"] = model
        model_cache["wd_tag_data"] = tag_data
        model_cache["wd_target_size"] = target_size
        model_cache["input_format"] = input_format
        model_cache["model_name"] = wdv3tagger.VIT_MODEL_DSV3_REPO
        print("  [OK] wd-vit-tagger-v3 loaded")
    except Exception as e:
        print(f"  [FAIL] Failed to load wd-vit-tagger-v3: {e}")
    
    print("Model loading complete")
    
    yield
    
    # Shutdown (cleanup if needed)
    print("Shutting down AI Image Auto Tagger API")

app = FastAPI(
    title="AI Image Auto Tagger API",
    description="Tag images using SmilingWolf/wd-vit-tagger-v3 model",
    version="2.0.0",
    lifespan=lifespan
)

# Request model with defaults from command.py
class TagRequest(BaseModel):
    image_path: str = Field(..., description="Absolute path to the image file")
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

@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "running",
        "service": "AI Image Auto Tagger API",
        "version": "2.0.0",
        "models": {
            "wd-vit-tagger-v3": model_cache["wd_model"] is not None
        }
    }

@app.post("/tag", response_model=TagResponse)
async def tag_image(request: TagRequest):
    """
    Tag a single image using WD-v3 model and optionally save to XMP sidecar
    
    Args:
        request: TagRequest with image path and tagging parameters
        
    Returns:
        TagResponse with processing status and detected tags
    """
    # Check if WD model is loaded
    if model_cache["wd_model"] is None:
        raise HTTPException(status_code=503, detail="WD-v3 model not loaded")
    
    # Validate file exists
    if not os.path.exists(request.image_path):
        raise HTTPException(status_code=404, detail=f"Image file not found: {request.image_path}")
    
    if not os.path.isfile(request.image_path):
        raise HTTPException(status_code=400, detail=f"Path is not a file: {request.image_path}")
    
    # Check file size
    file_size = os.path.getsize(request.image_path)
    if file_size < wdv3tagger.MIN_FILE_SIZE_BYTES:
        return TagResponse(
            status="skipped",
            message=f"File size too small ({file_size} bytes)",
            model=model_cache["model_name"] or "wd-vit-tagger-v3",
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
                tags_hierarchical = categorize_and_sort_tags(existing_tags, model_cache["wd_tag_data"])
                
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
    
    try:
        from PIL import Image
        
        # Process single image using wdv3tagger functions
        with Image.open(request.image_path) as image:
            processed_image = wdv3tagger.prepare_image(image, model_cache["wd_target_size"], model_cache["input_format"])
            
            # Validate processed image
            if processed_image is None:
                raise HTTPException(status_code=400, detail="Image preprocessing failed")
            
            # Validate shape based on input format
            if model_cache["input_format"].upper() == "NCHW":
                expected_shape = (1, 3, model_cache["wd_target_size"], model_cache["wd_target_size"])
            else:
                expected_shape = (1, model_cache["wd_target_size"], model_cache["wd_target_size"], 3)
            
            if processed_image.shape != expected_shape:
                raise HTTPException(status_code=400, detail=f"Invalid image dimensions: {processed_image.shape}")
            
            # Run inference
            preds = model_cache["wd_model"].run(None, {model_cache["wd_model"].get_inputs()[0].name: processed_image})[0]
        
        # Process predictions to get tags
        final_tags = wdv3tagger.process_predictions_with_thresholds(
            preds,
            model_cache["wd_tag_data"],
            request.character_thresh,
            request.general_thresh,
            request.hide_rating_tags,
            request.character_tags_first
        )
        
        # Sort tags alphabetically
        final_tags.sort()
        
        # Categorize tags by their type
        tags_hierarchical = categorize_and_sort_tags(final_tags, model_cache["wd_tag_data"])
        
        # Apply separator removal if requested
        if request.remove_separator:
            final_tags = [tag.replace("_", " ") for tag in final_tags]
            # Also apply to hierarchical tags
            tags_hierarchical = {
                cat: [tag.replace("_", " ") for tag in tags]
                for cat, tags in tags_hierarchical.items()
            }
        
        # Save to XMP if requested
        if request.save_xmp:
            output_to = "XMP"
            from xmphandler import XMPHandler
            
            sidecar_files = XMPHandler.get_xmp_sidecars_for_image(request.image_path)
            if len(sidecar_files) == 0:
                sidecar_files = [XMPHandler.create_xmp_sidecar(request.image_path, False)]
            
            for current_file in sidecar_files:
                handler = XMPHandler(current_file)
                for tag in final_tags:
                    handler.add_hierarchical_subject(f"{request.hierarchical_prefix}|{tag}")
                handler.save()
        
        return TagResponse(
            status="success",
            message=f"Successfully tagged image with {len(final_tags)} tags",
            model=model_cache["model_name"] or "wd-vit-tagger-v3",
            tags=final_tags,
            tags_hierarchical=tags_hierarchical
        )
    
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Processing error: {str(e)}")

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
    
    try:
        # Call the existing tag_images function with recursive=True
        status_msg, processed, skipped = wdv3tagger.tag_images(
            image_folder=request.image_path,
            recursive=True,
            general_thresh=request.general_thresh,
            character_thresh=request.character_thresh,
            hide_rating_tags=request.hide_rating_tags,
            character_tags_first=request.character_tags_first,
            remove_separator=request.remove_separator,
            overwrite_tags=request.overwrite_tags,
            hierarchical_prefix=request.hierarchical_prefix,
            output_to=output_to
        )
        
        processed_list = processed.split("\n") if processed else []
        skipped_list = skipped.split("\n") if skipped else []
        processed_count = len([p for p in processed_list if p.strip()])
        skipped_count = len([s for s in skipped_list if s.strip()])
        
        return TagResponse(
            status="success",
            message=f"Batch processing complete: {processed_count} processed, {skipped_count} skipped",
            model=model_cache["model_name"] or "wd-vit-tagger-v3",
            tags=[],  # Batch mode doesn't return individual tags
            tags_hierarchical={"general": [], "character": [], "rating": []}
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Processing error: {str(e)}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="AI Image Auto Tagger REST API Server"
    )
    parser.add_argument(
        "-p", "--port",
        type=int,
        default=8765,
        help="HTTP port to bind to (default: 8765)"
    )
    args = parser.parse_args()
    
    print(f"Starting AI Image Auto Tagger API Server on port {args.port}")
    print(f"Binding to 0.0.0.0:{args.port}")
    print(f"API Documentation: http://localhost:{args.port}/docs")
    
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=args.port,
        log_level="info"
    )

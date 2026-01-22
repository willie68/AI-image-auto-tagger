"""
Gradio Web UI for AI Image Tagger

This module provides the web-based user interface for the AI image tagging system.
It separates the UI logic from the core tagging functionality in ai_tagger.py.
"""

import gradio as gr
import ai_tagger


def create_interface():
    """Create and return the Gradio interface"""
    
    iface = gr.Interface(
        fn=ai_tagger.tag_images,
        inputs=[
            gr.Textbox(
                label="Enter the path to the image directory",
                info="Full path to the folder containing images"
            ),
            gr.Dropdown(
                choices=list(ai_tagger.MODELS.keys()),
                value=ai_tagger.ACTIVE_MODEL,
                label="Select Model",
                info="Choose the AI model to use for tagging"
            ),
            gr.Checkbox(
                label="Process subdirectories",
                value=True,
                info="Recursively process all subdirectories"
            ),
            gr.Slider(
                minimum=0,
                maximum=1,
                step=0.01,
                value=0.35,
                label="General tags threshold",
                info="Confidence threshold for general tags (0.0-1.0)"
            ),
            gr.Slider(
                minimum=0,
                maximum=1,
                step=0.01,
                value=0.85,
                label="Character tags threshold",
                info="Confidence threshold for character tags (0.0-1.0)"
            ),
            gr.Checkbox(
                label="Hide rating tags",
                value=True,
                info="Exclude safe/questionable/explicit rating tags"
            ),
            gr.Checkbox(
                label="Character tags first",
                info="Reorder tags to place character tags first"
            ),
            gr.Checkbox(
                label="Remove separator",
                value=False,
                info="Replace underscores with spaces in tags"
            ),
            gr.Checkbox(
                label="Overwrite existing metadata tags",
                value=False,
                info="Replace existing tags instead of merging"
            ),
            gr.Textbox(
                label="Hierarchical prefix for XMP tags",
                value="st",
                info="Prefix for hierarchical tagging (e.g., 'wd', 'ram', 'st')"
            ),
            gr.Radio(
                choices=["Text", "Metadata", "XMP"],
                value="XMP",
                label="Output format",
                info="Where to save the tags"
            ),
        ],
        outputs=[
            gr.Textbox(label="Status"),
            gr.Textbox(label="Processed Files"),
            gr.Textbox(label="Skipped Files")
        ],
        title="AI Image Tagger - Web UI",
        description="Tag all images in a directory using various AI models (WD-v3, EVA-v3, ConvNeXt-v3, CL-Tagger, CAMIE-Tagger). Supports JPG, JPEG, PNG, GIF, WEBP, BMP, TIFF. Check 'Remove separator' to replace '_' with spaces in tags.",
        examples=[
            ["C:\\MyImages", "wd-convnext-v3", True, 0.35, 0.85, True, False, False, False, "wd", "XMP"],
        ],
        allow_flagging="auto",
        flagging_dir="flagged_results"
    )
    
    return iface


def launch_ui(share=False, server_name="127.0.0.1", server_port=7860, model=None):
    """
    Launch the Gradio web interface
    
    Args:
        share: If True, create a public shareable link
        server_name: Server hostname (default: localhost)
        server_port: Server port (default: 7860)
        model: AI model to use (default: ACTIVE_MODEL)
    """
    if model:
        if model not in ai_tagger.MODELS:
            print(f"❌ Error: Unknown model '{model}'")
            print(f"Available models: {', '.join(ai_tagger.MODELS.keys())}")
            return
        ai_tagger.ACTIVE_MODEL = model
    
    iface = create_interface()
    print("🚀 Starting AI Image Tagger Web UI")
    print(f"📍 Available at: http://{server_name}:{server_port}")
    if model:
        print(f"🤖 Using model: {model}")
    print("💡 Tip: Use --share flag to create a public link")
    iface.launch(
        inbrowser=True,
        share=share,
        server_name=server_name,
        server_port=server_port
    )


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(
        description="AI Image Tagger - Web UI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python gui.py                                    # Launch on localhost:7860
  python gui.py --port 7860                       # Launch on custom port
  python gui.py --share                           # Create public shareable link
  python gui.py --host 0.0.0.0                    # Listen on all interfaces
  python gui.py --model wd-convnext-v3            # Use specific model
  python gui.py --port 7860 --model wd-v3         # Custom port + model
        """
    )
    
    parser.add_argument(
        "--host",
        type=str,
        default="127.0.0.1",
        help="Server hostname (default: 127.0.0.1, use 0.0.0.0 for all interfaces)"
    )
    
    parser.add_argument(
        "--port",
        type=int,
        default=7860,
        help="Server port (default: 7860)"
    )
    
    parser.add_argument(
        "--share",
        action="store_true",
        help="Create a public shareable link (requires ngrok account)"
    )
    
    parser.add_argument(
        "-m",
        "--model",
        type=str,
        default=None,
        choices=list(ai_tagger.MODELS.keys()),
        help=f"AI model to use for tagging (default: {ai_tagger.ACTIVE_MODEL})"
    )
    
    args = parser.parse_args()
    
    launch_ui(
        share=args.share,
        server_name=args.host,
        server_port=args.port,
        model=args.model
    )

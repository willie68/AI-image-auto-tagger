import ai_tagger
import argparse

if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        prog="image tagger",
        description="Tag images using AI models (WD-v3, EVA-v3, ConvNeXt-v3, etc.)",
        epilog="Example: python command.py -p P:\\pics -m wd-convnext-v3 -g 0.35 -c 0.85\n\nAvailable models: wd-vit-v3, wd-vit-large-v3, wd-eva02-large-tagger-v3 (alias: wd-eva-v3), wd-swinv2-v3, wd-convnext-v3, camie-tagger-v2",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "-p", "--path",
        type=str,
        required=True,
        help="Path to the image folder"
    )
    parser.add_argument(
        "-m", "--model",
        type=str,
        default=ai_tagger.ACTIVE_MODEL,
        choices=list(ai_tagger.MODELS.keys()),
        help=f"Model to use for tagging (default: {ai_tagger.ACTIVE_MODEL})"
    )
    parser.add_argument(
        "-r", "--recursive",
        action="store_true",
        help="Process subdirectories recursively"
    )
    parser.add_argument(
        "-g", "--general_thresh",
        type=float,
        default=0.35,
        help="General tag threshold (0.0-1.0, default: 0.35)"
    )
    parser.add_argument(
        "-c", "--character_thresh",
        type=float,
        default=0.85,
        help="Character tag threshold (0.0-1.0, default: 0.85)"
    )
    parser.add_argument(
        "--hide_rating_tags",
        action="store_true",
        help="Hide rating tags (safe, questionable, explicit)"
    )
    parser.add_argument(
        "--character_tags_first",
        action="store_true",
        help="Place character tags first in the output"
    )
    parser.add_argument(
        "-s", "--remove_separator",
        action="store_true",
        help="Remove underscores from tags (e.g., 'blue_hair' -> 'blue hair')"
    )
    parser.add_argument(
        "-w", "--overwrite_tags",
        action="store_true",
        help="Overwrite existing metadata tags"
    )
    parser.add_argument(
        "-o", "--output_to",
        type=str,
        default="XMP",
        choices=["Text", "Metadata", "XMP"],
        help="Output destination for tags (default: XMP)"
    )
    parser.add_argument(
        "-f", "--hierarchical_prefix",
        type=str,
        default="wd",
        help="Hierarchical prefix for XMP tags (e.g., 'wd', 'ram', 'st', default: wd)"
    )
    
    args = parser.parse_args()
    
    print(f"Processing path: {args.path}")
    print(f"Using model: {ai_tagger.MODELS[args.model].name}")
    print(f"\n=== Running Image Tagger ===")
    
    ai_tagger.tag_images(
        args.path,
        model=args.model,
        recursive=args.recursive,
        general_thresh=args.general_thresh,
        character_thresh=args.character_thresh,
        hide_rating_tags=args.hide_rating_tags,
        character_tags_first=args.character_tags_first,
        remove_separator=args.remove_separator,
        overwrite_tags=args.overwrite_tags,
        hierarchical_prefix=args.hierarchical_prefix,
        output_to=args.output_to
    )


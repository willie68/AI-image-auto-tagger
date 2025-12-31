import wdv3tagger
import argparse

if __name__ == '__main__':
    parser = argparse.ArgumentParser(prog="image tagger", description="Tag images using wd-vit-tagger-v3 model", epilog="Example: cmd.py -p P:\\pics")
    parser.add_argument("-p","--path", type=str, help="Path to the image folder")
    parser.add_argument("-r","--recursive", action="store_true", help="Process subdirectories recursively")
    parser.add_argument("-g","--general_thresh", type=float, default=0.35, help="General tag threshold")
    parser.add_argument("-c","--character_thresh", type=float, default=0.85, help="Character tag threshold")
    parser.add_argument("--hide_rating_tags", action="store_true", help="Hide rating tags")
    parser.add_argument("--character_tags_first", action="store_true", help="Place character tags first")
    parser.add_argument("-s","--remove_separator", action="store_true", help="Remove separator between general and character tags")
    parser.add_argument("-w","--overwrite_tags", action="store_true", help="Overwrite existing tags")
    parser.add_argument("-o","--output_to", type=str, default="XMP", help="Output destination for tags (Text, Metadata or XMP)")
    parser.add_argument("-f","--hierarchical_prefix", type=str, default="wd", help="Hierarchical prefix for XMP tags")
    args = parser.parse_args()
    
    if not args.path:
        print("ERROR: Path is required")
        exit(1)
    
    print(f"Processing path: {args.path}")
    print("\n=== Running WD-v3 Tagger ===")
    wdv3tagger.tag_images(args.path, 
                          recursive=args.recursive, 
                          general_thresh=args.general_thresh, 
                          character_thresh=args.character_thresh,
                          hide_rating_tags=args.hide_rating_tags, 
                          character_tags_first=args.character_tags_first, 
                          remove_separator=args.remove_separator, 
                          overwrite_tags=args.overwrite_tags, 
                          hierarchical_prefix=args.hierarchical_prefix,
                          output_to=args.output_to)
            print("RAM+ batch processing is not yet implemented in command.py")
        except ImportError as e:
            print(f"ERROR: RAM+ model not available: {e}")
            print("Install with: pip install git+https://github.com/xinyu1205/Recognize-Anything-in-the-Wild")


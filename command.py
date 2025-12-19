import wdv3tagger

import argparse

if __name__ == '__main__':
    parser = argparse.ArgumentParser(prog="image tagger", description="Tag images using wdv3tagger", epilog="Example: cmd.py -p P:\\pics")
    parser.add_argument("-p","--path", type=str, help="Path to the image folder")
    parser.add_argument("-r","--recursive", action="store_true", help="Process subdirectories recursively")
    parser.add_argument("-g","--general_thresh", type=float, default=0.35, help="General tag threshold")
    parser.add_argument("-c","--character_thresh", type=float, default=0.85, help="Character tag threshold")
    parser.add_argument("--hide_rating_tags", action="store_true", help="Hide rating tags")
    parser.add_argument("--character_tags_first", action="store_true", help="Place character tags first")
    parser.add_argument("-s","--remove_separator", action="store_true", help="Remove separator between general and character tags")
    parser.add_argument("-w","--overwrite_tags", action="store_true", help="Overwrite existing tags")
    parser.add_argument("-o","--output_to", type=str, default="XMP", help="Output destination for tags (Text, Metadata or XMP)")
    parser.add_argument("-f","--hierarchical_prefix", type=str, default="st", help="Hierarchical prefix for XMP tags")
    args = parser.parse_args()
    print(args.path)
#def tag_images(image_folder, recursive=True, general_thresh=0.35, character_thresh=0.85, hide_rating_tags=True, character_tags_first=False, remove_separator=False, overwrite_tags=False, hierarchical_prefix= "st", output_to="Metadata"):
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

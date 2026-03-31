import os
import sys


def find_non_mp4(root_path):
    if not os.path.isdir(root_path):
        print(f"Error: '{root_path}' is not a valid directory.", file=sys.stderr)
        sys.exit(1)

    non_mp4_files = []

    for dirpath, _, filenames in os.walk(root_path):
        for filename in filenames:
            if not filename.lower().endswith(".mp4"):
                full_path = os.path.join(dirpath, filename)
                non_mp4_files.append(full_path)

    if non_mp4_files:
        total = len(non_mp4_files)
        print(f"Found {total} non-MP4 file(s):\n")
        ext_counts = {}
        for i, path in enumerate(non_mp4_files, 1):
            size = os.path.getsize(path)
            if size >= 1_073_741_824:
                size_str = f"{size / 1_073_741_824:.2f} GB"
            elif size >= 1_048_576:
                size_str = f"{size / 1_048_576:.2f} MB"
            elif size >= 1024:
                size_str = f"{size / 1024:.2f} KB"
            else:
                size_str = f"{size} B"
            print(f"[{i}/{total}] ({size_str}) {path}")

            ext = os.path.splitext(path)[1].lower() or "(no extension)"
            ext_counts[ext] = ext_counts.get(ext, 0) + 1

        print(f"\nFile types found:")
        for ext, count in sorted(ext_counts.items()):
            print(f"  {ext}: {count}")
    else:
        print("All files are MP4.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python find_non_mp4.py <directory_path>", file=sys.stderr)
        sys.exit(1)

    find_non_mp4(sys.argv[1])

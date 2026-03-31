import os
import sys
import xxhash
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed

PARTIAL_BYTES = 64 * 1024  # 64 KB for the quick first-pass hash
CHUNK_SIZE = 1024 * 1024   # 1 MB chunks for full hash


def format_size(size):
    if size >= 1_073_741_824:
        return f"{size / 1_073_741_824:.2f} GB"
    elif size >= 1_048_576:
        return f"{size / 1_048_576:.2f} MB"
    elif size >= 1024:
        return f"{size / 1024:.2f} KB"
    return f"{size} B"


def hash_partial(path):
    h = xxhash.xxh3_128()
    with open(path, "rb") as f:
        h.update(f.read(PARTIAL_BYTES))
    return h.hexdigest()


def hash_full(path):
    h = xxhash.xxh3_128()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(CHUNK_SIZE), b""):
            h.update(chunk)
    return h.hexdigest()


def hash_group(paths, hash_fn, group_index, group_total):
    """Hash all paths in a group using a thread pool. Returns {hash: [paths]}."""
    hash_groups = defaultdict(list)
    total = len(paths)
    completed = 0
    with ThreadPoolExecutor() as executor:
        futures = {executor.submit(hash_fn, path): path for path in paths}
        for future in as_completed(futures):
            path = futures[future]
            try:
                h = future.result()
                hash_groups[h].append(path)
                completed += 1
                print(f"  [group {group_index}/{group_total}] file {completed}/{total} — {path}")
            except OSError:
                print(f"  Warning: could not read '{path}', skipping.")
    return hash_groups


def main():
    if len(sys.argv) != 2:
        print("Usage: python find_duplicates.py <directory_path>", file=sys.stderr)
        sys.exit(1)

    root_path = sys.argv[1]
    if not os.path.isdir(root_path):
        print(f"Error: '{root_path}' is not a valid directory.", file=sys.stderr)
        sys.exit(1)

    # --- Step 1: collect all files and sizes ---
    print("Scanning files...")
    size_groups = defaultdict(list)
    total_files = 0
    skipped_empty = 0

    for dirpath, _, filenames in os.walk(root_path):
        for filename in filenames:
            full_path = os.path.join(dirpath, filename)
            try:
                size = os.path.getsize(full_path)
                if size == 0:
                    skipped_empty += 1
                    continue
                size_groups[size].append(full_path)
                total_files += 1
            except OSError:
                print(f"  Warning: could not access '{full_path}', skipping.")

    print(f"Found {total_files} file(s) total." + (f" Skipped {skipped_empty} empty file(s)." if skipped_empty else ""))

    # --- Step 2: discard unique sizes ---
    candidates = {size: paths for size, paths in size_groups.items() if len(paths) > 1}
    candidate_count = sum(len(v) for v in candidates.values())

    if not candidates:
        print("No files share the same size. No duplicates.")
        sys.exit(0)

    print(f"{candidate_count} file(s) in {len(candidates)} size group(s) need hashing.\n")

    # --- Step 3: partial hash pass, then full hash only on partial matches ---
    duplicate_groups = []

    group_total = len(candidates)
    for group_index, (size, paths) in enumerate(sorted(candidates.items(), reverse=True), 1):
        print(f"\nGroup {group_index}/{group_total} — {format_size(size)} each, {len(paths)} file(s)")
        # For small files (<=64KB) partial hash == full hash, skip second pass
        if size <= PARTIAL_BYTES:
            final_groups = hash_group(paths, hash_full, group_index, group_total)
        else:
            partial_groups = hash_group(paths, hash_partial, group_index, group_total)
            final_groups = defaultdict(list)
            for partial_hash, partial_paths in partial_groups.items():
                if len(partial_paths) == 1:
                    continue
                full = hash_group(partial_paths, hash_full, group_index, group_total)
                final_groups.update(full)

        for h, dupes in final_groups.items():
            if len(dupes) > 1:
                duplicate_groups.append((size, h, dupes))

    # --- Step 4: report ---
    if not duplicate_groups:
        print("No duplicates found (files matched by size but not by content).")
        sys.exit(0)

    total_dupes = sum(len(dupes) - 1 for _, _, dupes in duplicate_groups)
    print(f"\nFound {len(duplicate_groups)} duplicate group(s), {total_dupes} redundant file(s):\n")

    # Sort each group so the oldest file (lowest mtime) is first — that's the one we keep
    for i, (size, h, dupes) in enumerate(duplicate_groups, 1):
        dupes.sort(key=lambda p: os.path.getmtime(p))
        print(f"  Group {i} — {format_size(size)} each — xxh3: {h}")
        print(f"    [keep]   {dupes[0]}")
        for path in dupes[1:]:
            print(f"    [delete] {path}")
        print()

    # --- Step 5: ask to delete ---
    while True:
        answer = input("Delete all redundant duplicates (keeping the oldest of each)? [y/n]: ").strip().lower()
        if answer in ("y", "n"):
            break

    if answer == "y":
        deleted = 0
        for _, _, dupes in duplicate_groups:
            for path in dupes[1:]:  # dupes[0] is the oldest, skip it
                try:
                    os.remove(path)
                    print(f"  Deleted {path}")
                    deleted += 1
                except OSError as e:
                    print(f"  Failed to delete '{path}': {e}")
        print(f"\nDeleted {deleted} file(s).")
    else:
        print("No files deleted.")


if __name__ == "__main__":
    main()

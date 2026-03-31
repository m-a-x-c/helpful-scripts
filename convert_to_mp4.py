import os
import sys
import subprocess


def format_size(size):
    if size >= 1_073_741_824:
        return f"{size / 1_073_741_824:.2f} GB"
    elif size >= 1_048_576:
        return f"{size / 1_048_576:.2f} MB"
    elif size >= 1024:
        return f"{size / 1024:.2f} KB"
    return f"{size} B"


def check_gpu():
    """Returns True if ffmpeg can use NVIDIA NVENC hardware encoding."""
    print("Checking GPU availability for ffmpeg...")
    result = subprocess.run(
        ["ffmpeg", "-hide_banner", "-encoders"],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    output = result.stdout.decode(errors="replace")
    if "h264_nvenc" in output:
        # Do a quick test encode to confirm it actually works at runtime
        test = subprocess.run(
            [
                "ffmpeg", "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "nullsrc=s=256x256:d=1",
                "-c:v", "h264_nvenc", "-f", "null", "-",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        if test.returncode == 0:
            print("GPU OK — using h264_nvenc (NVIDIA NVENC)\n")
            return True
        else:
            print("h264_nvenc listed but test failed — falling back to CPU (libx264)\n")
            return False
    else:
        print("h264_nvenc not available in this ffmpeg build — falling back to CPU (libx264)\n")
        return False


def find_non_mp4(root_path):
    files = []
    for dirpath, _, filenames in os.walk(root_path):
        for filename in filenames:
            if not filename.lower().endswith(".mp4"):
                full_path = os.path.join(dirpath, filename)
                files.append(full_path)
    return files


def print_files(files):
    total = len(files)
    for i, path in enumerate(files, 1):
        size_str = format_size(os.path.getsize(path))
        print(f"  [{i}/{total}] ({size_str}) {path}")


def convert_file(src_path, use_gpu):
    base, _ = os.path.splitext(src_path)
    dst_path = base + ".mp4"

    # Avoid overwriting an existing mp4
    if os.path.exists(dst_path):
        counter = 1
        while os.path.exists(dst_path):
            dst_path = f"{base}_{counter}.mp4"
            counter += 1

    video_codec = "h264_nvenc" if use_gpu else "libx264"

    quality_args = ["-cq", "18"] if use_gpu else ["-crf", "18"]
    result = subprocess.run(
        ["ffmpeg", "-i", src_path, "-c:v", video_codec] + quality_args + ["-c:a", "aac", "-y", dst_path],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    return dst_path, result.returncode, result.stderr.decode(errors="replace")


def ask(prompt):
    while True:
        answer = input(prompt + " [y/n]: ").strip().lower()
        if answer in ("y", "n"):
            return answer == "y"


def main():
    if len(sys.argv) < 2 or len(sys.argv) > 3:
        print("Usage: python convert_to_mp4.py <directory_path> [--gpu|--cpu]", file=sys.stderr)
        sys.exit(1)

    root_path = sys.argv[1]
    if not os.path.isdir(root_path):
        print(f"Error: '{root_path}' is not a valid directory.", file=sys.stderr)
        sys.exit(1)

    flag = sys.argv[2].lower() if len(sys.argv) == 3 else "--gpu"
    if flag not in ("--gpu", "--cpu"):
        print(f"Error: unknown option '{flag}'. Use --gpu or --cpu.", file=sys.stderr)
        sys.exit(1)

    # --- GPU check ---
    if flag == "--cpu":
        print("CPU mode selected — using libx264\n")
        use_gpu = False
    else:
        use_gpu = check_gpu()

    # --- Step 1: find and list ---
    files = find_non_mp4(root_path)
    if not files:
        print("All files are already MP4. Nothing to do.")
        sys.exit(0)

    print(f"Found {len(files)} non-MP4 file(s):\n")
    print_files(files)

    # --- Step 2: convert ---
    print(f"\nStarting conversion of {len(files)} file(s)...\n")

    total = len(files)
    failed = []     # list of (src_path, dst_path, stderr)
    succeeded = []  # list of (src_path, dst_path)

    for i, src in enumerate(files, 1):
        size_str = format_size(os.path.getsize(src))
        print(f"[{i}/{total}] Converting ({size_str}) {src}")
        print(f"         -> ", end="", flush=True)

        dst, code, stderr = convert_file(src, use_gpu)

        if code == 0:
            out_size_str = format_size(os.path.getsize(dst))
            print(f"{dst} ({out_size_str})  OK")
            succeeded.append((src, dst))
        else:
            print(f"FAILED")
            failed.append((src, dst, stderr))

    # --- Step 3: report summary ---
    print(f"\n--- Conversion summary ---")
    print(f"  Succeeded : {len(succeeded)}/{total}")
    print(f"  Failed    : {len(failed)}/{total}")

    # --- Step 4: delete originals for successful conversions ---
    if succeeded:
        print(f"\nDelete the {len(succeeded)} original non-MP4 file(s) that converted successfully?")
        if ask("Proceed with deletion"):
            for src, dst in succeeded:
                os.remove(src)
                print(f"  Deleted {src}")
            print("Done.")
        else:
            print("Skipped deletion.")

    # --- Step 5: handle failed conversions individually ---
    if failed:
        print(f"\n{len(failed)} file(s) failed to convert:")
        for src, dst, stderr in failed:
            print(f"\n  Source : {src}")
            print(f"  Output : {dst} (incomplete — will be removed)")
            print(f"  Error  : {stderr[-300:].strip()}")

            # Remove the incomplete output file if it exists
            if os.path.exists(dst):
                os.remove(dst)

            if ask(f"  Delete the original source file anyway"):
                os.remove(src)
                print(f"  Deleted {src}")
            else:
                print(f"  Kept {src}")


if __name__ == "__main__":
    main()

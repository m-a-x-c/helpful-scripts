import os
import sys
import subprocess

VIDEO_EXTENSIONS = {".mp4", ".mov", ".m4v", ".mkv", ".avi", ".wmv", ".flv", ".webm", ".mpeg", ".mpg", ".ts"}
OUTPUT_FOLDER_NAME = "reencoded"


def format_size(size):
    if size >= 1_073_741_824:
        return f"{size / 1_073_741_824:.2f} GB"
    elif size >= 1_048_576:
        return f"{size / 1_048_576:.2f} MB"
    elif size >= 1024:
        return f"{size / 1024:.2f} KB"
    return f"{size} B"


def check_gpu():
    print("Checking GPU availability for ffmpeg...")
    result = subprocess.run(
        ["ffmpeg", "-hide_banner", "-encoders"],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    output = result.stdout.decode(errors="replace")
    if "h264_nvenc" in output:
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


def main():
    if len(sys.argv) < 2 or len(sys.argv) > 3:
        print("Usage: python reencode_folder.py <folder_path> [--gpu|--cpu]", file=sys.stderr)
        sys.exit(1)

    src_dir = sys.argv[1]
    if not os.path.isdir(src_dir):
        print(f"Error: '{src_dir}' is not a valid directory.", file=sys.stderr)
        sys.exit(1)

    flag = sys.argv[2].lower() if len(sys.argv) == 3 else "--gpu"
    if flag not in ("--gpu", "--cpu"):
        print(f"Error: unknown option '{flag}'. Use --gpu or --cpu.", file=sys.stderr)
        sys.exit(1)

    if flag == "--cpu":
        print("CPU mode selected — using libx264\n")
        use_gpu = False
    else:
        use_gpu = check_gpu()

    video_codec = "h264_nvenc" if use_gpu else "libx264"
    quality_args = ["-cq", "18"] if use_gpu else ["-crf", "18"]

    # Collect all video files (non-recursive, just the specified folder)
    files = [
        f for f in os.listdir(src_dir)
        if os.path.isfile(os.path.join(src_dir, f))
        and os.path.splitext(f)[1].lower() in VIDEO_EXTENSIONS
    ]

    if not files:
        print("No video files found in the specified folder.")
        sys.exit(0)

    # Create output folder
    out_dir = os.path.join(src_dir, OUTPUT_FOLDER_NAME)
    os.makedirs(out_dir, exist_ok=True)

    total = len(files)
    print(f"Found {total} video file(s). Output folder: {out_dir}\n")

    succeeded = []
    failed = []

    for i, filename in enumerate(files, 1):
        src = os.path.join(src_dir, filename)
        base = os.path.splitext(filename)[0]
        dst = os.path.join(out_dir, base + ".mp4")

        src_size = format_size(os.path.getsize(src))
        print(f"[{i}/{total}] ({src_size}) {filename}")
        print(f"         -> ", end="", flush=True)

        result = subprocess.run(
            [
                "ffmpeg", "-i", src,
                "-c:v", video_codec,
            ] + quality_args + [
                "-c:a", "aac",
                "-map", "0",
                "-ignore_unknown",
                "-y", dst,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )

        if result.returncode == 0:
            dst_size = format_size(os.path.getsize(dst))
            print(f"{os.path.basename(dst)} ({dst_size})  OK")
            succeeded.append(filename)
        else:
            print("FAILED")
            failed.append((filename, result.stderr.decode(errors="replace")))
            if os.path.exists(dst):
                os.remove(dst)

    print(f"\n--- Summary ---")
    print(f"  Succeeded : {len(succeeded)}/{total}")
    print(f"  Failed    : {len(failed)}/{total}")

    if failed:
        print(f"\nFailed files:")
        for filename, stderr in failed:
            print(f"\n  {filename}")
            print(f"  Error: {stderr[-300:].strip()}")


if __name__ == "__main__":
    main()

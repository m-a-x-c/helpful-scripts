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
        print("Usage: python reencode_mp4.py <video_file> [--gpu|--cpu]", file=sys.stderr)
        sys.exit(1)

    src = sys.argv[1]
    if not os.path.isfile(src):
        print(f"Error: '{src}' is not a valid file.", file=sys.stderr)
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
    video_codec = "h264_nvenc" if use_gpu else "libx264"

    base, _ = os.path.splitext(src)
    dst = base + "_new.mp4"

    src_size = format_size(os.path.getsize(src))
    print(f"Source : {src} ({src_size})")
    print(f"Output : {dst}")
    print(f"Codec  : {video_codec}")
    print(f"\nReencoding...")

    quality_args = ["-cq", "18"] if use_gpu else ["-crf", "18"]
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

    if result.returncode != 0:
        print(f"\nFailed. ffmpeg error:\n")
        print(result.stderr.decode(errors="replace")[-1000:].strip())
        if os.path.exists(dst):
            os.remove(dst)
        sys.exit(1)

    dst_size = format_size(os.path.getsize(dst))
    print(f"Done.  Output: {dst} ({dst_size})")


if __name__ == "__main__":
    main()

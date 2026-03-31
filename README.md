# Helpful Scripts

A collection of Python utility scripts for file management, video processing, and system maintenance.

---

## Scripts

### `find_non_mp4.py`
Scans a folder recursively and lists all files that are not `.mp4`, showing each file's size and a breakdown by extension. Useful for auditing a video library before conversion.

**Usage:** `python find_non_mp4.py <directory>`

---

### `find_non_image.py`
Scans a folder recursively and lists all files that are not `.jpg`, `.jpeg`, or `.png`, with file sizes and a type breakdown. Useful for finding stray non-image files in a photo directory.

**Usage:** `python find_non_image.py <directory>`

---

### `find_duplicates.py`
Finds duplicate files in a folder using a two-pass xxHash strategy (partial hash first, then full hash on matches) to efficiently identify byte-for-byte duplicates. Reports duplicate groups with the oldest file marked to keep, then optionally deletes the redundant copies.

**Usage:** `python find_duplicates.py <directory>`
**Requires:** `pip install xxhash`

---

### `convert_to_mp4.py`
Converts all non-MP4 files in a folder to `.mp4` using ffmpeg, automatically using NVIDIA NVENC GPU encoding if available and falling back to CPU (`libx264`). After conversion, prompts to delete the original source files.

**Usage:** `python convert_to_mp4.py <directory> [--gpu|--cpu]`
**Requires:** `ffmpeg` on PATH

---

### `reencode_mp4.py`
Re-encodes a single MP4 file to a new copy (`_new.mp4`) using ffmpeg at quality CRF/CQ 18, with automatic GPU (NVENC) or CPU fallback. Useful for compressing or standardising a single video file.

**Usage:** `python reencode_mp4.py <video_file> [--gpu|--cpu]`
**Requires:** `ffmpeg` on PATH

---

### `reencode_folder.py`
Re-encodes all video files in a folder (mp4, mkv, mov, avi, and more) into a `reencoded/` subfolder as MP4s using ffmpeg, with GPU/CPU auto-detection. Unlike `convert_to_mp4.py`, it processes all video formats and never touches the originals.

**Usage:** `python reencode_folder.py <directory> [--gpu|--cpu]`
**Requires:** `ffmpeg` on PATH

---

### `wifi_watchdog.py`
Keeps `monerod.exe` running overnight by monitoring WiFi connectivity every 5 seconds and automatically reconnecting to `Superloop_WiFi` if the connection drops, then restarting monerod once the connection is restored. Must be run as Administrator.

**Usage:** `python wifi_watchdog.py` (run as Administrator)

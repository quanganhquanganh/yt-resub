#!/usr/bin/env python3
"""
Download a YouTube video with Japanese subtitles for Anki mining.

Usage:
    python download.py <URL> [--out-dir <dir>]

Output (saved to out-dir, default ./downloads/):
    <video_id>.mp4       — video (best quality ≤ 1080p)
    <video_id>.ja.vtt    — Japanese subtitles (manual preferred, auto fallback)
    <video_id>.info.json — metadata (title, channel, duration, etc.)

The .vtt file can be imported directly into subtitle_editor.html.
"""

import argparse
import sys
from pathlib import Path


def download(url: str, out_dir: Path) -> None:
    try:
        import yt_dlp
    except ImportError:
        sys.exit("yt-dlp is not installed. Run: pip install yt-dlp")

    out_dir.mkdir(parents=True, exist_ok=True)
    template = str(out_dir / "%(id)s.%(ext)s")

    ydl_opts = {
        "format": "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[height<=1080][ext=mp4]/best",
        "merge_output_format": "mp4",
        "outtmpl": template,
        # Subtitles: prefer manual Japanese, fall back to auto-generated
        "writesubtitles": True,
        "writeautomaticsub": True,
        "subtitleslangs": ["ja"],
        "subtitlesformat": "vtt",
        # Metadata JSON for source_ref fields
        "writeinfojson": True,
        "quiet": False,
        "no_warnings": False,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        video_id = info.get("id", "unknown")

    print(f"\nDone. Files saved to: {out_dir}/")
    for f in sorted(out_dir.glob(f"{video_id}.*")):
        print(f"  {f.name}")
    print("\nNext step: open subtitle_editor.html and import the .vtt file.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Download YouTube video + JP subtitles")
    parser.add_argument("url", help="YouTube video URL")
    parser.add_argument("--out-dir", default="downloads", help="Output directory (default: ./downloads)")
    args = parser.parse_args()

    download(args.url, Path(args.out_dir))


if __name__ == "__main__":
    main()

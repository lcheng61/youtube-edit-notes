#!/usr/bin/env python3
"""
Extract video editing technique notes from YouTube video transcripts.

Usage:
  python extract_notes.py urls.txt
  python extract_notes.py "Liked videos.csv"
  python extract_notes.py https://www.youtube.com/watch?v=abc123
  python extract_notes.py urls.txt --limit 10 --output my_notes/
"""

import argparse
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import anthropic


def parse_input(source: str) -> list[dict]:
    """Parse input: CSV file, text file, or single URL."""
    if source.startswith("http"):
        return [{"url": source}]

    path = Path(source)
    if not path.exists():
        print(f"Error: {source} not found", file=sys.stderr)
        sys.exit(1)

    if path.suffix.lower() == ".csv":
        return _parse_takeout_csv(path)
    return _parse_url_list(path)


def _parse_takeout_csv(path: Path) -> list[dict]:
    """Parse Google Takeout 'Liked videos.csv' — columns: Video ID, Playlist Video Creation Timestamp."""
    videos = []
    with open(path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            video_id = row.get("Video ID", "").strip()
            if video_id:
                videos.append({"url": f"https://www.youtube.com/watch?v={video_id}"})
    return videos


def _parse_url_list(path: Path) -> list[dict]:
    """Parse plain text file with one YouTube URL per line. Lines starting with # are skipped."""
    videos = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                videos.append({"url": line})
    return videos


def download_transcript(url: str, work_dir: Path) -> tuple[str | None, str]:
    """
    Download transcript via yt-dlp into work_dir.
    Returns (vtt_path, video_title) — vtt_path is None if no captions available.
    """
    result = subprocess.run(
        [
            "yt-dlp",
            "--write-auto-sub",
            "--skip-download",
            "--sub-format", "vtt",
            "--sub-lang", "en",
            "--write-info-json",
            "-o", str(work_dir / "%(id)s"),
            "--no-warnings",
            "--quiet",
            url,
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )

    title = ""
    for info_file in work_dir.glob("*.info.json"):
        with open(info_file) as f:
            info = json.load(f)
        title = info.get("title", "")
        break

    vtt_files = list(work_dir.glob("*.vtt"))
    if not vtt_files:
        return None, title

    return str(vtt_files[0]), title


def parse_vtt(vtt_path: str) -> str:
    """
    Convert YouTube VTT auto-captions to plain text.

    YouTube VTT repeats overlapping cue content (each cue shows current + upcoming words).
    Strategy: for each cue, only keep text that wasn't already in the previous cue.
    """
    with open(vtt_path, encoding="utf-8") as f:
        content = f.read()

    # Split into blocks separated by blank lines
    blocks = re.split(r"\n\n+", content)

    result = []
    prev_text = ""

    for block in blocks:
        lines = []
        for line in block.strip().split("\n"):
            line = line.strip()
            if (
                not line
                or line.startswith("WEBVTT")
                or line.startswith("Kind:")
                or line.startswith("Language:")
                or "-->" in line
                or re.match(r"^\d+$", line)
            ):
                continue
            # Strip HTML tags (YouTube adds <c>, <00:00:00.000>, etc.)
            line = re.sub(r"<[^>]+>", "", line).strip()
            if line:
                lines.append(line)

        if not lines:
            continue

        text = " ".join(lines)
        # Skip if this cue is a prefix of or identical to the previous one
        if prev_text and prev_text.startswith(text):
            continue
        # Append only the new portion when this cue extends the previous
        if text.startswith(prev_text) and prev_text:
            new_part = text[len(prev_text):].strip()
            if new_part:
                result.append(new_part)
        else:
            result.append(text)
        prev_text = text

    return " ".join(result)


def extract_techniques(transcript: str, title: str, client: anthropic.Anthropic) -> str:
    """
    Call Claude API to extract editing techniques from transcript.
    Returns markdown-formatted notes string.
    """
    # Limit transcript length to avoid excessive tokens (~12k chars ≈ ~3k tokens)
    truncated = transcript[:14000]

    prompt = f"""You are analyzing a YouTube video transcript to extract video editing skills, techniques, and tips.

Video title: {title or "Unknown"}

Transcript:
{truncated}

Extract all video editing techniques, tools, workflows, and tips from this transcript. Format your response as structured markdown notes. Only include sections that have relevant content — skip any section with nothing to add.

## Key Techniques
Specific editing techniques, methods, or approaches mentioned.

## Tools & Software
Software names, plugins, effects, presets, or hardware mentioned.

## Workflow & Process
Efficiency tips, organizational strategies, or step-by-step processes.

## Color Grading
Color grading, color correction, LUTs, or look development advice.

## Audio
Audio editing, mixing, sound design, or music tips.

## Motion & Effects
Transitions, motion graphics, visual effects, or animation.

## Key Takeaways
2–3 most important and actionable lessons from this video.

Be specific and use concrete details from the transcript. If the video doesn't have enough editing content to fill a section, omit that section entirely."""

    parts = []
    with client.messages.stream(
        model="claude-opus-5",
        max_tokens=2048,
        thinking={"type": "adaptive"},
        messages=[{"role": "user", "content": prompt}],
    ) as stream:
        for text in stream.text_stream:
            parts.append(text)
            print(".", end="", flush=True)
    print()

    return "".join(parts)


def sanitize_filename(title: str) -> str:
    """Convert a video title into a safe filename slug."""
    if not title:
        return "unknown"
    slug = re.sub(r"[^\w\s-]", "", title)
    slug = re.sub(r"\s+", "_", slug.strip())
    return slug[:60] or "unknown"


def save_notes(notes: str, title: str, url: str, output_dir: Path) -> Path:
    """Write notes markdown file, avoiding filename collisions."""
    base = sanitize_filename(title)
    candidate = output_dir / f"{base}.md"
    counter = 1
    while candidate.exists():
        candidate = output_dir / f"{base}_{counter}.md"
        counter += 1

    with open(candidate, "w", encoding="utf-8") as f:
        f.write(f"# {title or 'Unknown Video'}\n\n")
        f.write(f"**Source:** {url}\n\n")
        f.write("---\n\n")
        f.write(notes)

    return candidate


def main():
    parser = argparse.ArgumentParser(
        description="Extract video editing technique notes from YouTube transcripts",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python extract_notes.py urls.txt
  python extract_notes.py "Liked videos.csv"
  python extract_notes.py https://www.youtube.com/watch?v=abc123
  python extract_notes.py urls.txt --limit 10 --output my_notes/
        """,
    )
    parser.add_argument(
        "input",
        help="YouTube URL, plain-text file of URLs (one per line), or Google Takeout 'Liked videos.csv'",
    )
    parser.add_argument(
        "-o", "--output",
        default="notes",
        help="Directory for output markdown files (default: notes/)",
    )
    parser.add_argument(
        "-t", "--transcripts",
        default=".transcripts",
        help="Directory to cache downloaded transcripts (default: .transcripts/)",
    )
    parser.add_argument(
        "-n", "--limit",
        type=int,
        help="Process only the first N videos",
    )
    parser.add_argument(
        "--api-key",
        help="Anthropic API key (default: ANTHROPIC_API_KEY env var)",
    )
    args = parser.parse_args()

    if not shutil.which("yt-dlp"):
        print("Error: yt-dlp not found. Install it with: pip install yt-dlp", file=sys.stderr)
        sys.exit(1)

    output_dir = Path(args.output)
    transcript_dir = Path(args.transcripts)
    output_dir.mkdir(parents=True, exist_ok=True)
    transcript_dir.mkdir(parents=True, exist_ok=True)

    client = anthropic.Anthropic(api_key=args.api_key or os.environ.get("ANTHROPIC_API_KEY"))

    videos = parse_input(args.input)
    if args.limit:
        videos = videos[: args.limit]

    if not videos:
        print("No videos found in input.")
        sys.exit(1)

    print(f"Processing {len(videos)} video(s)...\n")

    succeeded, failed = 0, []

    for i, video in enumerate(videos, 1):
        url = video["url"]
        print(f"[{i}/{len(videos)}] {url}")

        # Isolate each video's downloaded files in its own subdirectory
        vid_id = url.split("v=")[-1].split("&")[0] if "v=" in url else f"video_{i}"
        vid_dir = transcript_dir / vid_id
        vid_dir.mkdir(exist_ok=True)

        print("  Downloading transcript...", end=" ", flush=True)
        try:
            vtt_path, title = download_transcript(url, vid_dir)
        except subprocess.TimeoutExpired:
            print("TIMEOUT")
            failed.append(url)
            continue
        except Exception as e:
            print(f"ERROR: {e}")
            failed.append(url)
            continue

        if not vtt_path:
            print("no captions available (private, deleted, or no auto-captions)")
            failed.append(url)
            continue
        print("done")

        title = title or vid_id
        print(f"  Title: {title}")

        transcript_text = parse_vtt(vtt_path)
        if len(transcript_text) < 100:
            print("  Transcript too short — skipping")
            failed.append(url)
            continue
        print(f"  Transcript length: {len(transcript_text):,} chars")

        print("  Extracting techniques", end="", flush=True)
        try:
            notes = extract_techniques(transcript_text, title, client)
        except anthropic.APIError as e:
            print(f"\n  Claude API error: {e}")
            failed.append(url)
            continue

        notes_path = save_notes(notes, title, url, output_dir)
        print(f"  Saved: {notes_path}")
        succeeded += 1
        print()

    print("=" * 50)
    print(f"Done. {succeeded}/{len(videos)} succeeded.")
    if succeeded:
        print(f"Notes saved in: {output_dir}/")
    if failed:
        print(f"\nFailed ({len(failed)}):")
        for url in failed:
            print(f"  {url}")


if __name__ == "__main__":
    main()

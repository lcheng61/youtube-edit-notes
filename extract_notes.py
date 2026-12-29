#!/usr/bin/env python3
"""
Extract video editing technique notes from YouTube video transcripts.

Extraction mode (auto-detected):
  - If ANTHROPIC_API_KEY is set (or --api-key given): uses Claude AI
  - Otherwise: uses keyword/heuristic extraction (no API key needed)
  - --no-api: force heuristic mode even if a key is available

Usage:
  python extract_notes.py video_editing_playlist.csv
  python extract_notes.py video_editing_playlist.csv --output notes/ --limit 10
  python extract_notes.py https://www.youtube.com/watch?v=abc123
  python extract_notes.py urls.txt --no-api
"""

import argparse
import csv
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path


# ---------------------------------------------------------------------------
# Input parsing
# ---------------------------------------------------------------------------

def parse_input(source: str) -> list[dict]:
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
    """Parse Google Takeout playlist CSV — columns: Video ID, Playlist Video Creation Timestamp."""
    videos = []
    with open(path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            video_id = row.get("Video ID", "").strip()
            if video_id:
                videos.append({"url": f"https://www.youtube.com/watch?v={video_id}"})
    return videos


def _parse_url_list(path: Path) -> list[dict]:
    videos = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                videos.append({"url": line})
    return videos


# ---------------------------------------------------------------------------
# Transcript download + VTT parsing
# ---------------------------------------------------------------------------

def download_transcript(url: str, work_dir: Path) -> tuple[str | None, str]:
    """Download transcript via yt-dlp. Returns (vtt_path, title)."""
    subprocess.run(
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
    return (str(vtt_files[0]) if vtt_files else None, title)


def parse_vtt(vtt_path: str) -> str:
    """
    Convert YouTube VTT auto-captions to plain text.
    YouTube VTT repeats overlapping cue content; keep only each cue's new portion.
    """
    with open(vtt_path, encoding="utf-8") as f:
        content = f.read()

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
            line = re.sub(r"<[^>]+>", "", line).strip()
            if line:
                lines.append(line)

        if not lines:
            continue

        text = " ".join(lines)
        if prev_text and prev_text.startswith(text):
            continue
        if text.startswith(prev_text) and prev_text:
            new_part = text[len(prev_text):].strip()
            if new_part:
                result.append(new_part)
        else:
            result.append(text)
        prev_text = text

    return " ".join(result)


# ---------------------------------------------------------------------------
# Claude API extraction
# ---------------------------------------------------------------------------

def extract_techniques_api(transcript: str, title: str, api_key: str) -> str:
    """Call Claude API to extract editing techniques. Returns markdown."""
    import anthropic

    client = anthropic.Anthropic(api_key=api_key)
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

Be specific and use concrete details from the transcript. Omit sections with nothing to add."""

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


# ---------------------------------------------------------------------------
# Heuristic extraction (no API key required)
# ---------------------------------------------------------------------------

_TECHNIQUE_KEYWORDS: dict[str, tuple[int, list[str]]] = {
    "step_by_step": (3, [
        "step", "start by", "begin with", "first thing", "last step",
        "how to", "i'll show you", "let me show",
    ]),
    "instruction": (3, [
        "you can", "you should", "you need to", "you want to", "you have to",
        "make sure", "don't forget", "important", "key is",
        "tip ", "trick ", "shortcut",
    ]),
    "sequence": (2, [
        " first ", " second ", " third ", " then ", " next ", " finally ",
        "after that", "now we", "once you",
    ]),
    "action": (2, [
        "click", "press", "drag", "select", "go to", "enable",
        "disable", "toggle", "adjust", "set ", "increase", "decrease",
        "add ", "remove", "delete", "copy", "paste", "duplicate",
        "export", "import", "render", "apply",
    ]),
    "editing_vocab": (2, [
        "cut", "trim", "splice", "blend", "fade", "dissolve",
        "transition", "keyframe", "color grade", "color grading",
        "timeline", "sequence", "clip", "layer", "track", "node",
        "effect", "filter", "preset", "lut", "opacity", "mask",
        "contrast", "saturation", "exposure", "highlights", "shadows",
        "b-roll", "a-roll", "jump cut", "j-cut", "l-cut",
        "motion blur", "slow motion", "time lapse", "speed ramp",
        "audio mix", "sound design", "music sync",
    ]),
    "tools": (2, [
        "davinci resolve", "premiere pro", "final cut", "capcut",
        "after effects", "blender", "lightroom", "photoshop",
        "protools", "audition", "audacity", "fcpx", "resolve", "fusion",
    ]),
}

_TOOL_NAMES = [
    "davinci resolve", "premiere pro", "final cut pro", "final cut",
    "capcut", "after effects", "blender", "lightroom", "photoshop",
    "adobe audition", "audacity", "protools", "imovie", "kdenlive",
    "fcpx", "resolve", "fusion", "motion",
]


def _score_sentence(s: str) -> int:
    sl = s.lower()
    total = 0
    for _cat, (weight, keywords) in _TECHNIQUE_KEYWORDS.items():
        for kw in keywords:
            if kw in sl:
                total += weight
                break
    return total


def _find_tools(text: str) -> list[str]:
    tl = text.lower()
    seen: set[str] = set()
    found = []
    for tool in _TOOL_NAMES:
        if tool in tl and tool not in seen:
            seen.add(tool)
            found.append(tool.title())
    return found


def _split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", text)
    result = []
    for s in parts:
        s = s.strip()
        if not s:
            continue
        if len(s) > 180:
            sub = re.split(r"\s+(?:and|but|so|because|since)\s+", s)
            result.extend(p.strip() for p in sub if p.strip())
        else:
            result.append(s)
    return result


def extract_techniques_heuristic(transcript: str, title: str) -> str:
    """Extract editing techniques via keyword scoring (no API). Returns markdown."""
    sentences = _split_sentences(transcript)
    scored = [(s, _score_sentence(s)) for s in sentences]

    high = sorted([(s, sc) for s, sc in scored if sc >= 3], key=lambda x: -x[1])
    medium = sorted([(s, sc) for s, sc in scored if sc == 2], key=lambda x: -x[1])
    tools = _find_tools(transcript)

    out: list[str] = []

    if high:
        out.append("## Key Techniques & Instructions\n")
        seen: set[str] = set()
        for s, _ in high[:20]:
            key = s.lower()[:55]
            if key not in seen:
                seen.add(key)
                out.append(f"- {s}")

    if tools:
        out.append("\n## Software & Tools Mentioned\n")
        out.extend(f"- {t}" for t in tools)

    if medium:
        out.append("\n## Workflow & Tips\n")
        seen = set()
        for s, _ in medium[:15]:
            key = s.lower()[:55]
            if key not in seen:
                seen.add(key)
                out.append(f"- {s}")

    out.append("\n## Transcript Excerpt\n")
    out.append("```")
    out.append(transcript[:2500])
    if len(transcript) > 2500:
        out.append(f"\n... [{len(transcript) - 2500:,} more characters not shown]")
    out.append("```")

    if not high and not medium:
        return (
            "*No clear editing techniques found by keyword analysis.*\n\n"
            f"**Transcript ({len(transcript):,} chars):**\n\n"
            f"```\n{transcript[:4000]}\n```"
        )

    return "\n".join(out)


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

def sanitize_filename(title: str) -> str:
    if not title:
        return "unknown"
    slug = re.sub(r"[^\w\s-]", "", title)
    slug = re.sub(r"\s+", "_", slug.strip())
    return slug[:60] or "unknown"


def save_notes(notes: str, title: str, url: str, output_dir: Path, mode: str) -> Path:
    base = sanitize_filename(title)
    candidate = output_dir / f"{base}.md"
    counter = 1
    while candidate.exists():
        candidate = output_dir / f"{base}_{counter}.md"
        counter += 1

    with open(candidate, "w", encoding="utf-8") as f:
        f.write(f"# {title or 'Unknown Video'}\n\n")
        f.write("**Labels:** Video editing\n\n")
        f.write(f"**Source:** {url}\n")
        f.write(f"**Extraction:** {mode}\n\n")
        f.write("---\n\n")
        f.write(notes)

    return candidate


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description=(
            "Extract video editing technique notes from YouTube transcripts. "
            "Uses Claude AI if ANTHROPIC_API_KEY is set, otherwise falls back to keyword extraction."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python extract_notes.py video_editing_playlist.csv
  python extract_notes.py urls.txt --limit 10 --output my_notes/
  python extract_notes.py https://www.youtube.com/watch?v=abc123
  python extract_notes.py video_editing_playlist.csv --no-api
        """,
    )
    parser.add_argument(
        "input",
        help="YouTube URL, plain-text URL list, or Google Takeout playlist CSV",
    )
    parser.add_argument(
        "-o", "--output",
        default="notes",
        help="Output directory for markdown files (default: notes/)",
    )
    parser.add_argument(
        "-t", "--transcripts",
        default=".transcripts",
        help="Directory to cache downloaded VTT files (default: .transcripts/)",
    )
    parser.add_argument(
        "-n", "--limit",
        type=int,
        help="Process only the first N videos",
    )
    parser.add_argument(
        "--api-key",
        help="Anthropic API key (overrides ANTHROPIC_API_KEY env var)",
    )
    parser.add_argument(
        "--no-api",
        action="store_true",
        help="Skip Claude API; use keyword/heuristic extraction only",
    )
    args = parser.parse_args()

    if not shutil.which("yt-dlp"):
        print("Error: yt-dlp not found. Install with: pip install yt-dlp", file=sys.stderr)
        sys.exit(1)

    output_dir = Path(args.output)
    transcript_dir = Path(args.transcripts)
    output_dir.mkdir(parents=True, exist_ok=True)
    transcript_dir.mkdir(parents=True, exist_ok=True)

    # Decide mode
    api_key = args.api_key or os.environ.get("ANTHROPIC_API_KEY", "")
    use_api = bool(api_key) and not args.no_api

    if use_api:
        mode_label = "Claude AI (claude-opus-5)"
        print(f"Extraction mode: {mode_label}")
    else:
        mode_label = "keyword heuristics (no API)"
        if not api_key and not args.no_api:
            print("ANTHROPIC_API_KEY not set — using keyword/heuristic extraction.")
        else:
            print("Extraction mode: keyword heuristics (--no-api)")
    print()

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
        print(f"  Transcript: {len(transcript_text):,} chars")

        if use_api:
            print("  Extracting with Claude", end="", flush=True)
            try:
                notes = extract_techniques_api(transcript_text, title, api_key)
                this_mode = mode_label
            except Exception as e:
                print(f"\n  API error: {e} — falling back to heuristic")
                notes = extract_techniques_heuristic(transcript_text, title)
                this_mode = "keyword heuristics (API fallback)"
        else:
            print("  Extracting with heuristics...", end=" ", flush=True)
            notes = extract_techniques_heuristic(transcript_text, title)
            this_mode = mode_label
            print("done")

        notes_path = save_notes(notes, title, url, output_dir, this_mode)
        print(f"  Saved: {notes_path}")
        succeeded += 1
        print()

    print("=" * 55)
    print(f"Done. {succeeded}/{len(videos)} succeeded.")
    if succeeded:
        print(f"Notes in: {output_dir}/")
    if failed:
        print(f"\nFailed ({len(failed)}):")
        for u in failed:
            print(f"  {u}")


if __name__ == "__main__":
    main()

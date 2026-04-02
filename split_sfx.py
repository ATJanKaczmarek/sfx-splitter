#!/usr/bin/env python3
"""Split sound effect packages into individual files using silence detection."""

import subprocess
import re
import os
import sys

FFMPEG = "/opt/homebrew/bin/ffmpeg"
FFPROBE = "/opt/homebrew/bin/ffprobe"
SFX_DIR = "/Volumes/MicroSD/SFX"

PACKAGES = [
    {
        "file": "freesound_community-250_clicks_collection-59616.mp3",
        "output_dir": "250_clicks_collection",
        "noise": "-35dB",
        "silence_dur": 0.15,
        "padding": 0.04,
    },
    {
        "file": "freesound_community-keyboard-sounds-pack-70188.mp3",
        "output_dir": "keyboard-sounds-pack",
        "noise": "-35dB",
        "silence_dur": 0.3,
        "padding": 0.05,
    },
    {
        "file": "freesound_community-telv-152-sound-effects-together-55241.mp3",
        "output_dir": "telv-152-sound-effects",
        "noise": "-35dB",
        "silence_dur": 0.05,
        "padding": 0.02,
    },
    {
        "file": "liecio-menu-button-user-interface-pack-190041.mp3",
        "output_dir": "menu-button-ui-pack",
        "noise": "-35dB",
        "silence_dur": 0.2,
        "padding": 0.05,
    },
    {
        "file": "freesound_community-pop-tarts-wrapping-72437.mp3",
        "output_dir": "pop-tarts-wrapping",
        "noise": "-35dB",
        "silence_dur": 0.3,
        "padding": 0.05,
    },
]


def get_duration(filepath):
    result = subprocess.run(
        [FFPROBE, "-v", "quiet", "-show_entries", "format=duration",
         "-of", "csv=p=0", filepath],
        capture_output=True, text=True
    )
    return float(result.stdout.strip())


def detect_segments(filepath, noise, silence_dur, min_sound_dur=0.05):
    """Return list of (start, end) tuples for non-silent audio segments."""
    result = subprocess.run(
        [FFMPEG, "-i", filepath,
         "-af", f"silencedetect=noise={noise}:d={silence_dur}",
         "-f", "null", "-"],
        capture_output=True, text=True
    )
    output = result.stderr

    silence_starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", output)]
    silence_ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", output)]
    total_dur = get_duration(filepath)

    # Build list of silence intervals [start, end]
    silences = []
    # Handle case where file starts with silence (silence_start before any silence_end)
    si, ei = 0, 0
    while si < len(silence_starts) and ei < len(silence_ends):
        s = silence_starts[si]
        e = silence_ends[ei]
        if e > s:
            silences.append((s, e))
            si += 1
            ei += 1
        else:
            ei += 1

    # Derive sound segments as gaps between silences
    raw_segments = []
    prev_end = 0.0

    for (s_start, s_end) in silences:
        if s_start > prev_end + min_sound_dur:
            raw_segments.append((prev_end, s_start))
        prev_end = s_end

    # After last silence
    if total_dur > prev_end + min_sound_dur:
        raw_segments.append((prev_end, total_dur))

    return raw_segments, total_dur


def extract_segment(src, dst, start, end, padding):
    padded_start = max(0.0, start - padding)
    duration = (end + padding) - padded_start
    subprocess.run(
        [FFMPEG, "-y", "-ss", str(padded_start), "-t", str(duration),
         "-i", src, "-c", "copy", dst],
        capture_output=True
    )


def main():
    for pkg in PACKAGES:
        src = os.path.join(SFX_DIR, pkg["file"])
        out_dir = os.path.join(SFX_DIR, pkg["output_dir"])
        os.makedirs(out_dir, exist_ok=True)

        base = os.path.splitext(pkg["file"])[0]
        ext = os.path.splitext(pkg["file"])[1]

        print(f"\nProcessing: {pkg['file']}")
        segments, total_dur = detect_segments(src, pkg["noise"], pkg["silence_dur"])
        print(f"  Found {len(segments)} segments (total duration: {total_dur:.2f}s)")

        for i, (start, end) in enumerate(segments, 1):
            out_file = os.path.join(out_dir, f"{base}_{i:03d}{ext}")
            seg_dur = end - start
            print(f"  [{i:03d}] {start:.3f}s - {end:.3f}s  ({seg_dur:.3f}s)")
            extract_segment(src, out_file, start, end, pkg["padding"])

        print(f"  -> Saved {len(segments)} files to {out_dir}/")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        name = sys.argv[1]
        # Zuerst in der bekannten PACKAGES-Liste suchen
        PACKAGES[:] = [p for p in PACKAGES if p["file"] == name or p["output_dir"] == name]
        if not PACKAGES:
            # Datei direkt im SFX_DIR suchen (neue/unbekannte Dateien)
            candidates = [
                f for f in os.listdir(SFX_DIR)
                if f == name and os.path.splitext(f)[1] in (".mp3", ".wav", ".m4a", ".flac", ".ogg")
            ]
            if not candidates:
                # Auch ohne Erweiterung suchen
                candidates = [
                    f for f in os.listdir(SFX_DIR)
                    if os.path.splitext(f)[0] == name
                    and os.path.splitext(f)[1] in (".mp3", ".wav", ".m4a", ".flac", ".ogg")
                ]
            if candidates:
                fname = candidates[0]
                output_dir = os.path.splitext(fname)[0]
                print(f"Unbekannte Datei – verwende Standardparameter (noise=-35dB, silence_dur=0.3, padding=0.05)")
                PACKAGES[:] = [{
                    "file": fname,
                    "output_dir": output_dir,
                    "noise": "-35dB",
                    "silence_dur": 0.3,
                    "padding": 0.05,
                }]
            else:
                print(f"Fehler: Datei '{name}' nicht gefunden in {SFX_DIR}")
                sys.exit(1)
    main()

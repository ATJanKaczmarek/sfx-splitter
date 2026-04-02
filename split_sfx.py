#!/usr/bin/env python3
"""Split sound effect packages into individual files using silence detection."""

import argparse
import glob
import re
import os
import subprocess
import sys

FFMPEG = "/opt/homebrew/bin/ffmpeg"
FFPROBE = "/opt/homebrew/bin/ffprobe"
SFX_DIR = "/Volumes/MicroSD/SFX"

AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".flac", ".ogg"}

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


# ---------------------------------------------------------------------------
# Audio helpers
# ---------------------------------------------------------------------------

def get_duration(filepath):
    result = subprocess.run(
        [FFPROBE, "-v", "quiet", "-show_entries", "format=duration",
         "-of", "csv=p=0", filepath],
        capture_output=True, text=True,
    )
    return float(result.stdout.strip())


def detect_segments(filepath, noise, silence_dur, min_sound_dur=0.05):
    """Return list of (start, end) tuples for non-silent audio segments."""
    result = subprocess.run(
        [FFMPEG, "-i", filepath,
         "-af", f"silencedetect=noise={noise}:d={silence_dur}",
         "-f", "null", "-"],
        capture_output=True, text=True,
    )
    output = result.stderr

    silence_starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", output)]
    silence_ends   = [float(x) for x in re.findall(r"silence_end: ([\d.]+)",   output)]
    total_dur = get_duration(filepath)

    # Pair silence_start / silence_end correctly even when the file starts
    # with silence (silence_start appears before the matching silence_end).
    silences = []
    si, ei = 0, 0
    while si < len(silence_starts) and ei < len(silence_ends):
        s, e = silence_starts[si], silence_ends[ei]
        if e > s:
            silences.append((s, e))
            si += 1
            ei += 1
        else:
            ei += 1

    # Gaps between silences = sound segments
    segments = []
    prev_end = 0.0
    for s_start, s_end in silences:
        if s_start > prev_end + min_sound_dur:
            segments.append((prev_end, s_start))
        prev_end = s_end
    if total_dur > prev_end + min_sound_dur:
        segments.append((prev_end, total_dur))

    return segments, total_dur


def auto_tune_silence_dur(filepath, noise="-35dB"):
    """
    Try several silence_dur values and return the one that yields the most
    plausible number of segments (score: prefer values where segment count
    is stable across neighbouring steps, avoiding extremes).
    """
    candidates = [0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5]
    counts = {}
    for d in candidates:
        segs, _ = detect_segments(filepath, noise, d)
        counts[d] = len(segs)

    # Penalise extremes: we want a value where the count is in the "stable"
    # middle – not spiking (too fine) or collapsing (too coarse).
    values = list(counts.values())
    median = sorted(values)[len(values) // 2]
    best = min(counts, key=lambda d: abs(counts[d] - median))

    print(f"  [auto-tune] tested silence_dur values: "
          + ", ".join(f"{d}→{counts[d]}" for d in candidates))
    print(f"  [auto-tune] selected silence_dur={best} ({counts[best]} segments)")
    return best


def extract_segment(src, dst, start, end, padding, normalize=False):
    padded_start = max(0.0, start - padding)
    duration = (end + padding) - padded_start

    if normalize:
        # Two-pass loudnorm for broadcast-standard normalisation (-23 LUFS)
        subprocess.run(
            [FFMPEG, "-y",
             "-ss", str(padded_start), "-t", str(duration), "-i", src,
             "-af", "loudnorm=I=-23:TP=-1:LRA=11",
             dst],
            capture_output=True,
        )
    else:
        subprocess.run(
            [FFMPEG, "-y",
             "-ss", str(padded_start), "-t", str(duration), "-i", src,
             "-c", "copy", dst],
            capture_output=True,
        )


# ---------------------------------------------------------------------------
# Core processing
# ---------------------------------------------------------------------------

def process_package(pkg, args):
    src = os.path.join(SFX_DIR, pkg["file"])
    if not os.path.isfile(src):
        print(f"  [skip] Datei nicht gefunden: {src}")
        return

    noise       = pkg.get("noise", "-35dB")
    silence_dur = pkg.get("silence_dur")
    padding     = pkg.get("padding", 0.05)
    out_dir     = os.path.join(SFX_DIR, pkg["output_dir"])
    base        = os.path.splitext(pkg["file"])[0]
    ext         = os.path.splitext(pkg["file"])[1]

    print(f"\nProcessing: {pkg['file']}")

    # Feature 1 – auto-tune silence_dur for unknown files
    if silence_dur is None or pkg.get("auto_tune"):
        silence_dur = auto_tune_silence_dur(src, noise)

    segments, total_dur = detect_segments(src, noise, silence_dur)

    # Feature 3 – filter by minimum segment duration
    if args.min_duration > 0:
        before = len(segments)
        segments = [(s, e) for s, e in segments if (e - s) >= args.min_duration]
        dropped = before - len(segments)
        if dropped:
            print(f"  [min-duration={args.min_duration}s] dropped {dropped} segment(s)")

    print(f"  Found {len(segments)} segments (total duration: {total_dur:.2f}s)")

    # Feature 2 – dry-run: only print, don't write
    if args.dry_run:
        for i, (start, end) in enumerate(segments, 1):
            print(f"  [{i:03d}] {start:.3f}s – {end:.3f}s  ({end - start:.3f}s)")
        print(f"  [dry-run] würde {len(segments)} Dateien schreiben → {out_dir}/")
        return

    os.makedirs(out_dir, exist_ok=True)
    for i, (start, end) in enumerate(segments, 1):
        out_file = os.path.join(out_dir, f"{base}_{i:03d}{ext}")
        seg_dur  = end - start
        print(f"  [{i:03d}] {start:.3f}s – {end:.3f}s  ({seg_dur:.3f}s)"
              + (" [normalize]" if args.normalize else ""))
        extract_segment(src, out_file, start, end, padding, normalize=args.normalize)

    print(f"  -> Saved {len(segments)} files to {out_dir}/")


# ---------------------------------------------------------------------------
# Argument parsing & entry point
# ---------------------------------------------------------------------------

def resolve_packages(patterns):
    """
    Turn a list of name/glob patterns into PACKAGES entries.
    Supports:
      - known package file names or output_dir names
      - exact file names of unknown files
      - glob patterns like 'pack_*.mp3'
    """
    known_by_file   = {p["file"]:       p for p in PACKAGES}
    known_by_outdir = {p["output_dir"]: p for p in PACKAGES}
    resolved = []
    seen = set()

    for pattern in patterns:
        # 1. Exact match in known PACKAGES
        if pattern in known_by_file:
            pkg = known_by_file[pattern]
        elif pattern in known_by_outdir:
            pkg = known_by_outdir[pattern]
        else:
            # 2. Glob expansion inside SFX_DIR
            matched_files = glob.glob(os.path.join(SFX_DIR, pattern))
            if not matched_files:
                # Try bare name as filename
                matched_files = glob.glob(os.path.join(SFX_DIR, pattern + ".*"))
            if not matched_files:
                print(f"[warn] Kein Match für '{pattern}' in {SFX_DIR} – übersprungen.")
                continue
            for fpath in sorted(matched_files):
                fname = os.path.basename(fpath)
                ext   = os.path.splitext(fname)[1].lower()
                if ext not in AUDIO_EXTENSIONS:
                    continue
                if fname in seen:
                    continue
                seen.add(fname)
                if fname in known_by_file:
                    resolved.append(known_by_file[fname])
                else:
                    print(f"  Unbekannte Datei – verwende Standardparameter + auto-tune: {fname}")
                    resolved.append({
                        "file":       fname,
                        "output_dir": os.path.splitext(fname)[0],
                        "noise":      "-35dB",
                        "silence_dur": None,   # triggers auto-tune
                        "padding":    0.05,
                        "auto_tune":  True,
                    })
            continue

        if pkg["file"] not in seen:
            seen.add(pkg["file"])
            resolved.append(pkg)

    return resolved


def build_arg_parser():
    parser = argparse.ArgumentParser(
        description="Splits sound effect packages into individual clips.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Beispiele:
  python3 split_sfx.py                          # alle bekannten Pakete
  python3 split_sfx.py my-pack.mp3             # eine Datei
  python3 split_sfx.py "sfx_*.mp3"             # Wildcard
  python3 split_sfx.py my-pack.mp3 --dry-run   # Vorschau ohne Schreiben
  python3 split_sfx.py my-pack.mp3 --min-duration 0.3
  python3 split_sfx.py my-pack.mp3 --normalize
        """,
    )
    parser.add_argument(
        "files", nargs="*",
        help="Dateiname(n) oder Glob-Muster (z.B. 'pack_*.mp3'). "
             "Ohne Angabe werden alle bekannten Pakete verarbeitet.",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Segmente berechnen und anzeigen, aber keine Dateien schreiben.",
    )
    parser.add_argument(
        "--min-duration", type=float, default=0.0, metavar="SEC",
        help="Segmente kürzer als SEC Sekunden werden übersprungen (z.B. 0.3).",
    )
    parser.add_argument(
        "--normalize", action="store_true",
        help="Lautstärke jedes Clips auf -23 LUFS normalisieren (loudnorm).",
    )
    return parser


def main():
    parser = build_arg_parser()
    args = parser.parse_args()

    # Determine which packages to process
    if args.files:
        packages = resolve_packages(args.files)
    else:
        packages = PACKAGES

    if not packages:
        print("Keine Dateien zum Verarbeiten gefunden.")
        sys.exit(1)

    # Summary header
    flags = []
    if args.dry_run:      flags.append("dry-run")
    if args.min_duration: flags.append(f"min-duration={args.min_duration}s")
    if args.normalize:    flags.append("normalize")
    if flags:
        print(f"Optionen: {', '.join(flags)}")

    total_saved = 0
    for pkg in packages:
        process_package(pkg, args)

    print("\nFertig.")


if __name__ == "__main__":
    main()

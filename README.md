# SFX Splitter

A Python script that automatically splits sound effect packages (long audio files containing multiple sounds) into individual files using silence detection via ffmpeg.

## Requirements

- Python 3
- [ffmpeg](https://ffmpeg.org/) (including `ffprobe`)

Install ffmpeg on macOS via Homebrew:
```bash
brew install ffmpeg
```

## Usage

```bash
# Split a specific file
python3 split_sfx.py my-sound-pack.mp3

# Split multiple files using a wildcard
python3 split_sfx.py "sfx_*.mp3"

# Split all known packages at once
python3 split_sfx.py

# Preview without writing any files
python3 split_sfx.py my-sound-pack.mp3 --dry-run

# Skip clips shorter than 0.3 seconds
python3 split_sfx.py my-sound-pack.mp3 --min-duration 0.3

# Normalize volume of all clips to -23 LUFS
python3 split_sfx.py my-sound-pack.mp3 --normalize

# Combine flags
python3 split_sfx.py "sfx_*.mp3" --dry-run --min-duration 0.5 --normalize
```

The script creates a subfolder named after the audio file and places all extracted clips inside it.

**Example:**
```
SFX/
├── my-sound-pack.mp3
├── split_sfx.py
└── my-sound-pack/
    ├── my-sound-pack_001.mp3
    ├── my-sound-pack_002.mp3
    └── ...
```

## Options

| Flag | Description |
|---|---|
| `--dry-run` | Calculate and display segments without writing any files |
| `--min-duration SEC` | Skip segments shorter than `SEC` seconds (e.g. `0.3`) |
| `--normalize` | Normalize the volume of every clip to -23 LUFS using ffmpeg's `loudnorm` filter |

## How It Works

1. **Silence detection** – ffmpeg's `silencedetect` filter scans the audio for quiet gaps between sounds.
2. **Auto-tuning** – For unknown files, the script automatically tests multiple silence threshold values and picks the one that yields the most plausible number of segments.
3. **Segment filtering** – Segments shorter than `--min-duration` are discarded before extraction.
4. **Segment extraction** – Each non-silent region is extracted as a separate file (with a small padding to avoid cutting too sharply).
5. **Optional normalization** – All clips can be normalized to a consistent loudness level (-23 LUFS).

## Configuration

At the top of `split_sfx.py` you can configure the path to your SFX folder:

```python
SFX_DIR = "/Volumes/MicroSD/SFX"
```

For files already in the `PACKAGES` list, parameters are pre-tuned per file. For new/unknown files, the script runs **auto-tuning** to pick a suitable `silence_dur` and falls back to these defaults:

| Parameter | Default | Description |
|---|---|---|
| `noise` | `-35dB` | Noise threshold – audio below this level counts as silence |
| `silence_dur` | auto | Minimum silence duration in seconds to trigger a split |
| `padding` | `0.05` | Seconds of padding added around each extracted clip |

To permanently add a new file with custom parameters, add an entry to the `PACKAGES` list in the script:

```python
{
    "file": "my-sound-pack.mp3",
    "output_dir": "my-sound-pack",
    "noise": "-35dB",
    "silence_dur": 0.3,
    "padding": 0.05,
},
```

## What Gets Skipped

The script is designed to leave certain files untouched:

- Files **under 5 seconds** – too short to be a package
- Files with **continuous sound** – no meaningful silence gaps to split on

These files should simply not be passed to the script.

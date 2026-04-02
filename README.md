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

# Split all known packages at once
python3 split_sfx.py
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

## How It Works

1. **Silence detection** – ffmpeg's `silencedetect` filter scans the audio for quiet gaps between sounds.
2. **Segment extraction** – Each non-silent region is extracted as a separate file (with a small padding around it to avoid cutting too sharply).
3. **Smart pairing** – The script correctly handles edge cases like files that start or end with silence, and consecutive silences with very short sounds between them.

## Configuration

At the top of `split_sfx.py` you can configure the path to your SFX folder:

```python
SFX_DIR = "/Volumes/MicroSD/SFX"
```

For files already in the `PACKAGES` list, parameters are pre-tuned per file. For unknown new files, these defaults are used:

| Parameter | Default | Description |
|---|---|---|
| `noise` | `-35dB` | Noise threshold – audio below this level counts as silence |
| `silence_dur` | `0.3` | Minimum silence duration in seconds to trigger a split |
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

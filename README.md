# AI Video Generator for YouTube

Automation system that combines Google Slides images with text scripts to produce horizontal videos (1920x1080) with AI voice narration and dynamic subtitles.

---

## Requirements

- **OS:** macOS 12+ or Ubuntu 22.04+
- **Python:** 3.10 or higher
- **RAM:** 8 GB minimum
- **ffmpeg:** required for video export

---

## Quick Installation (macOS)

### 1. Install Homebrew and ffmpeg

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
brew install ffmpeg
```

### 2. Clone the project

```bash
git clone https://github.com/pabloWizeline/genVideosAI.git
cd genVideosAI
```

### 3. Run the automatic installer

```bash
python3 install.py
```

This automatically:
- Installs all Python dependencies
- Downloads AI models (~337 MB)
- Creates `slides/`, `scripts/`, `output/`, `voices/` folders

### 4. Verify installation

```bash
python3 generator.py
```

---

## Installation on Ubuntu/Linux

```bash
sudo apt update && sudo apt install -y python3-venv ffmpeg fonts-liberation
git clone https://github.com/pabloWizeline/genVideosAI.git
cd genVideosAI
python3 -m venv env
source env/bin/activate
python3 install.py
```

---

## Project Structure

```
genVideosAI/
├── generator.py          # Main script
├── install.py            # Automatic installer
├── requirements.txt      # Python dependencies
├── pyproject.toml        # Package config
├── .env.example          # API key template (copy to .env)
├── kokoro-v1.0.onnx      # AI model (downloaded by install.py)
├── voices-v1.0.bin       # Voice file (downloaded by install.py)
├── slides/               # Input images (1920x1080)
│   ├── slide_1.png
│   └── slide_N.png
├── scripts/              # Input scripts (English)
│   ├── script_1.txt
│   └── script_N.txt
├── output/               # Generated videos
│   ├── video_1.mp4
│   └── video_N.mp4
├── voices/               # Generated audio files
│   ├── voice_1.wav
│   └── voice_N.wav
└── final_video.mp4       # Concatenated result
```

---

## Usage

### Step 1: Prepare input files

Place your files in the corresponding folders:

```
slides/
├── slide_1.png    ← 1920x1080 image
├── slide_2.png
└── slide_N.png

scripts/
├── script_1.txt   ← English text for AI narration
├── script_2.txt
└── script_N.txt
```

**IMPORTANT:** Numbers must match between `slide_N.png` and `script_N.txt`

### Step 2: Generate all videos

```bash
python3 generator.py
```

This command:
1. Generates each individual video in `output/video_N.mp4`
2. Automatically concatenates all into `final_video.mp4` at root

### Step 3: Only concatenate existing videos

If you already have generated videos and only want to concatenate:

```bash
python3 generator.py --concat
```

Final video is saved as `final_video.mp4` at project root.

---

## Complete Example

```bash
# 1. Install
python3 install.py

# 2. Prepare files (do this manually)
# Place slide_1.png in slides/
# Place script_1.txt in scripts/

# 3. Generate video
python3 generator.py

# 4. Video will be at:
#    - output/video_1.mp4 (individual)
#    - final_video.mp4 (concatenated)
```

---

## TTS Voice Configuration

The generator supports three TTS providers. By default uses **Kokoro** (free, offline, no API key needed).

### Changing the provider

Copy the example config and edit it:

```bash
cp .env.example .env
```

Then open `.env` and set your provider:

```env
# Options: kokoro | openai | elevenlabs
TTS_PROVIDER=openai
```

### Provider comparison

| Provider | Quality | Cost | Requires |
|---|---|---|---|
| `kokoro` (default) | Good | Free / offline | Nothing extra |
| `openai` | Excellent | ~$30 / 1M chars | API key + `pip install openai` |
| `elevenlabs` | Hyperrealistic | ~$0.50 / 1K chars | API key + `pip install elevenlabs` |

### OpenAI TTS setup

```bash
pip3 install openai
```

```env
TTS_PROVIDER=openai
OPENAI_API_KEY=sk-...
OPENAI_VOICE=onyx
```

Available voices: `alloy`, `echo`, `fable`, `onyx` (deep/narrative), `nova`, `shimmer`

### ElevenLabs TTS setup

```bash
pip3 install elevenlabs
```

```env
TTS_PROVIDER=elevenlabs
ELEVENLABS_API_KEY=...
ELEVENLABS_VOICE_ID=pNInz6obpgDQGcFmaJgB
```

Browse voice IDs at [elevenlabs.io/app/voice-library](https://elevenlabs.io/app/voice-library)

---

## Changing the Kokoro voice

Kokoro includes 50+ built-in voices. To list them all:

```python
from kokoro_onnx import Kokoro
k = Kokoro("kokoro-v1.0.onnx", "voices-v1.0.bin")
print(k.get_voices())
```

To change the voice, edit these two lines in `generator.py`:

```python
KOKORO_VOICE = "bm_fable"   # ← change to any voice from the list
KOKORO_SPEED = 0.92         # ← 0.85 slower / 1.0 normal / 1.2 faster
```

**Recommended voices for educational/narrative content:**

| Voice | Style |
|---|---|
| `bm_fable` | British male — warm, storytelling (current default) |
| `bm_george` | British male — classic narrator, deep |
| `bm_daniel` | British male — professional, authoritative |
| `am_michael` | American male — educator, clear |
| `am_onyx` | American male — deep, authoritative |

---

## Output Format

| Property    | Value             |
|-------------|-------------------|
| Resolution  | 1920x1080 (16:9)  |
| Video codec | H.264 (libx264)   |
| Audio codec | AAC               |
| Pixel format| yuv420p           |
| FPS         | 30                |
| Faststart   | Yes               |
| Default voice | bm_fable (British male, Kokoro) |

---

## Troubleshooting

### ffmpeg not found

```bash
# macOS
brew install ffmpeg

# Ubuntu
sudo apt install ffmpeg
```

### Font error

The script auto-detects the correct font on macOS and Linux. If it fails:

```bash
# macOS: install Arial from Font Book
# Ubuntu:
sudo apt install fonts-liberation
```

### Models not downloading

Download manually:

```bash
curl -L -o kokoro-v1.0.onnx https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx
curl -L -o voices-v1.0.bin https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
```

### Memory error

Kokoro model uses CPU. Close other heavy processes before running.

---

## License

MIT

# AGENTS.md

## What this is

Single-script Python project (`generator.py`) that generates AI-narrated videos from slide images + text scripts. Uses Kokoro ONNX for TTS and MoviePy/ffmpeg for video composition.

## Commands

```bash
python3 install.py              # First-time setup (deps + model download ~337MB)
python3 generator.py            # Generate all videos + concatenate
python3 generator.py --concat   # Concatenate only (from output/ folder)
```

## TTS Provider configuration

Set `TTS_PROVIDER` in a `.env` file (copy `.env.example` to get started):

| Provider | Quality | Cost | Setup |
|---|---|---|---|
| `kokoro` (default) | Good, offline | Free | `python3 install.py` |
| `openai` | Excellent | ~$30/1M chars | `pip install openai` + API key |
| `elevenlabs` | Hyperrealistic | ~$0.50/1K chars | `pip install elevenlabs` + API key |

OpenAI recommended voices for narration: `onyx` (deep), `fable` (British).
ElevenLabs voice IDs: browse at https://elevenlabs.io/app/voice-library

No test suite, linter, or typecheck commands exist.

## Input conventions

Slides and scripts must be **numbered pairs** with matching IDs:
- `slides/slide_1.png` + `scripts/script_1.txt`
- `slides/slide_2.png` + `scripts/script_2.txt`

Slides must be 1920x1080. Scripts are plain English text (used for TTS + subtitles).

`detect_video_count()` auto-detects pairs by scanning `slide_*.png` files and checking for matching `script_*.txt`. Processing runs from index 1 to max detected ID sequentially.

## Output structure

- `output/video_N.mp4` — individual videos (per slide+script pair)
- `voices/voice_N.wav` — generated TTS audio
- `final_video.mp4` — concatenated result at project root

## Text pre-processing

`preprocess_for_tts()` runs on every script before TTS generation. It adds natural pause markers:
- **Kokoro/OpenAI**: ellipsis `...` after `.!?`, `..` after `:`, commas replacing em-dashes, `...` between paragraphs
- **ElevenLabs**: SSML `<break time="Xms"/>` tags (700ms after sentences, 300ms after commas, 900ms between paragraphs)

Subtitles always use the **original clean text** — never the TTS-preprocessed version.

## Critical gotchas

- **Concatenation sort**: Video files are sorted numerically (`key=lambda f: int(...)`), not lexicographically. Don't revert this to plain `sorted()` — it will break ordering for 10+ videos.
- **Font detection**: `generator.py` auto-detects a bold system font at startup. Fails hard if none found. macOS needs Arial/Helvetica; Linux needs `fonts-liberation` or DejaVu.
- **Model files required**: `kokoro-v1.0.onnx` + `voices-v1.0.bin` must exist at project root. Script exits immediately if missing. Run `install.py` or download manually.
- **ffmpeg required**: Not a Python dep — must be installed at OS level (`brew install ffmpeg` / `apt install ffmpeg`).
- **MoviePy pinned**: `moviepy==1.0.3` (v1.x API, not v2). Uses `from moviepy.editor import ...`.
- **Memory**: Kokoro TTS runs on CPU. Close heavy processes before generating.
- **Numbering gaps**: `detect_video_count()` uses max ID, so gaps (e.g., 1,2,5) will skip 3,4 with a warning but won't error. Concatenation only includes files that exist in `output/`.

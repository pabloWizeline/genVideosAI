import os
import re
import sys
import wave
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont
from moviepy.editor import AudioFileClip, VideoClip, VideoFileClip, concatenate_videoclips

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# --- PATH CONFIGURATION ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SLIDES_DIR = os.path.join(BASE_DIR, "slides")
SCRIPTS_DIR = os.path.join(BASE_DIR, "scripts")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
VOICES_DIR = os.path.join(BASE_DIR, "voices")

# --- TTS PROVIDER CONFIGURATION ---
TTS_PROVIDER = os.getenv("TTS_PROVIDER", "kokoro").lower()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_VOICE = os.getenv("OPENAI_VOICE", "onyx")
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "")
ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "pNInz6obpgDQGcFmaJgB")

# --- KOKORO LOCAL MODEL (lazy-loaded, only when provider=kokoro) ---
MODEL_ONNX = os.path.join(BASE_DIR, "kokoro-v1.0.onnx")
VOICES_BIN = os.path.join(BASE_DIR, "voices-v1.0.bin")
KOKORO_VOICE = "bm_fable"
KOKORO_SPEED = 0.92
_kokoro_instance = None


def _get_kokoro():
    global _kokoro_instance
    if _kokoro_instance is None:
        try:
            from kokoro_onnx import Kokoro
        except ImportError:
            print("Error: kokoro-onnx not installed. Run: pip install kokoro-onnx")
            sys.exit(1)
        print("Loading Kokoro local TTS model...")
        _kokoro_instance = Kokoro(MODEL_ONNX, VOICES_BIN)
    return _kokoro_instance


# --- AUTO DETECT SYSTEM FONT (macOS / Linux) ---
FONT_CANDIDATES = [
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Supplemental/Helvetica.ttc",
    "/Library/Fonts/Arial Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
]

SYSTEM_FONT = next((f for f in FONT_CANDIDATES if os.path.exists(f)), None)
if SYSTEM_FONT is None:
    print("Error: No bold system font found.")
    print("   Install fonts-liberation (Linux) or use Arial (macOS).")
    sys.exit(1)

print(f"Using font: {SYSTEM_FONT}")


def _validate_provider():
    """Fail fast with clear errors if the selected provider is misconfigured."""
    if TTS_PROVIDER == "kokoro":
        if not os.path.exists(MODEL_ONNX) or not os.path.exists(VOICES_BIN):
            print("Error: Kokoro model files missing from project root.")
            print("   Run: python3 install.py")
            sys.exit(1)
    elif TTS_PROVIDER == "openai":
        if not OPENAI_API_KEY:
            print("Error: OPENAI_API_KEY not set. Add it to your .env file.")
            sys.exit(1)
        try:
            import openai  # noqa: F401
        except ImportError:
            print("Error: openai package not installed.")
            print("   Run: pip install openai")
            sys.exit(1)
    elif TTS_PROVIDER == "elevenlabs":
        if not ELEVENLABS_API_KEY:
            print("Error: ELEVENLABS_API_KEY not set. Add it to your .env file.")
            sys.exit(1)
        try:
            from elevenlabs.client import ElevenLabs  # noqa: F401
        except ImportError:
            print("Error: elevenlabs package not installed.")
            print("   Run: pip install elevenlabs")
            sys.exit(1)
    else:
        print(f"Error: Unknown TTS_PROVIDER '{TTS_PROVIDER}'.")
        print("   Valid options: kokoro | openai | elevenlabs")
        sys.exit(1)

    print(f"TTS provider: {TTS_PROVIDER.upper()}")


# --- TEXT PRE-PROCESSING FOR RHYTHM & PAUSES ---
def preprocess_for_tts(text, provider="kokoro"):
    """
    Convert raw script text into TTS-ready text with natural pause markers.

    Operates on clean text (from file). Do NOT use the output for subtitles —
    it contains pause markers that should not be displayed.
    """
    # Split on blank lines to treat each paragraph as a unit
    paragraphs = [p.strip() for p in re.split(r'\n{2,}', text) if p.strip()]

    processed = []
    for para in paragraphs:
        # Collapse inline newlines and extra spaces within the paragraph
        para = re.sub(r'\n', ' ', para)
        para = re.sub(r' {2,}', ' ', para)

        if provider == "elevenlabs":
            # ElevenLabs supports SSML <break> tags for precise pause control
            para = re.sub(r'([.!?])\s+', r'\1 <break time="700ms"/> ', para)
            para = re.sub(r'([,;])\s+', r'\1 <break time="300ms"/> ', para)
            para = re.sub(r'([:])\s+', r'\1 <break time="400ms"/> ', para)
            para = re.sub(r'\s*—\s*', ' <break time="400ms"/> ', para)
        else:
            # OpenAI TTS and Kokoro treat ellipsis as a natural pause beat
            para = re.sub(r'([.!?])\s+', r'\1 ... ', para)
            para = re.sub(r'([:])\s+', r'\1 .. ', para)
            para = re.sub(r'\s*—\s*', ', ', para)
            para = re.sub(r' {2,}', ' ', para)

        processed.append(para)

    # Insert a longer pause between paragraphs
    if provider == "elevenlabs":
        separator = ' <break time="900ms"/> '
    else:
        separator = ' ... '

    return separator.join(processed)


# --- TTS PROVIDER IMPLEMENTATIONS ---
def _generate_openai(text, audio_path):
    from openai import OpenAI
    client = OpenAI(api_key=OPENAI_API_KEY)

    tts_text = preprocess_for_tts(text, "openai")
    print(f"  [OpenAI tts-1-hd | voice: {OPENAI_VOICE}]")

    response = client.audio.speech.create(
        model="tts-1-hd",
        voice=OPENAI_VOICE,
        input=tts_text,
        response_format="wav",
    )
    with open(audio_path, "wb") as f:
        f.write(response.content)


def _generate_elevenlabs(text, audio_path):
    from elevenlabs.client import ElevenLabs
    client = ElevenLabs(api_key=ELEVENLABS_API_KEY)

    tts_text = preprocess_for_tts(text, "elevenlabs")
    print(f"  [ElevenLabs eleven_turbo_v2 | voice: {ELEVENLABS_VOICE_ID}]")

    audio_generator = client.text_to_speech.convert(
        voice_id=ELEVENLABS_VOICE_ID,
        text=tts_text,
        model_id="eleven_turbo_v2",
        output_format="pcm_22050",
    )
    pcm_bytes = b"".join(audio_generator)

    with wave.open(audio_path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)   # 16-bit
        wf.setframerate(22050)
        wf.writeframes(pcm_bytes)


def _generate_kokoro(text, audio_path):
    kokoro = _get_kokoro()
    tts_text = preprocess_for_tts(text, "kokoro")
    print(f"  [Kokoro ONNX local | voice: {KOKORO_VOICE} | speed: {KOKORO_SPEED}]")

    samples, sample_rate = kokoro.create(tts_text, voice=KOKORO_VOICE, speed=KOKORO_SPEED, lang="en-us")
    sf.write(audio_path, samples, sample_rate)


def generate_audio(text, audio_path):
    """Dispatch TTS generation to the configured provider."""
    print("Generating voice synthesis...")
    if TTS_PROVIDER == "openai":
        _generate_openai(text, audio_path)
    elif TTS_PROVIDER == "elevenlabs":
        _generate_elevenlabs(text, audio_path)
    else:
        _generate_kokoro(text, audio_path)
    print(f"  Voice saved: {audio_path}")


# --- SUBTITLE HELPERS ---
def split_text_into_phrases(text):
    """Split clean script text (no TTS markers) into subtitle display phrases."""
    text = re.sub(r'\n+', ' ', text)
    text = re.sub(r'\s+', ' ', text)
    phrases = re.split(r'(?<=[.?!,])\s+', text)
    return [p.strip() for p in phrases if p.strip()]


def draw_subtitle_on_slide(slide_array, phrase_text, font_path, video_width, video_height):
    font = ImageFont.truetype(font_path, 24)
    max_text_width = int(video_width * 0.85)
    max_lines = 3

    img = Image.fromarray(slide_array).convert("RGB")
    draw_obj = ImageDraw.Draw(img)

    words = phrase_text.split()
    lines = []
    current_line = ""
    truncated = False

    for word in words:
        test = f"{current_line} {word}".strip()
        bbox_test = draw_obj.textbbox((0, 0), test, font=font)
        if (bbox_test[2] - bbox_test[0]) > max_text_width and current_line:
            if len(lines) >= max_lines - 1:
                truncated = True
                break
            lines.append(current_line)
            current_line = word
        else:
            current_line = test

    if current_line and not truncated:
        if len(lines) < max_lines:
            lines.append(current_line)
    elif truncated and current_line:
        while len(current_line.split()) > 1:
            test_short = " ".join(current_line.split()[:-1]) + " ..."
            bbox_test = draw_obj.textbbox((0, 0), test_short, font=font)
            if (bbox_test[2] - bbox_test[0]) <= max_text_width:
                current_line = test_short
                break
        lines.append(current_line)

    sample_bbox = draw_obj.textbbox((0, 0), "Ay", font=font)
    line_height = sample_bbox[3] - sample_bbox[1] + 6
    total_text_height = line_height * len(lines)
    y_start = video_height - 80 - total_text_height

    y_text = y_start
    for line in lines:
        bbox_line = draw_obj.textbbox((0, 0), line, font=font)
        line_width = bbox_line[2] - bbox_line[0]
        x_text = (video_width - line_width) // 2
        for dx in range(-2, 3):
            for dy in range(-2, 3):
                draw_obj.text((x_text + dx, y_text + dy), line, font=font, fill=(0, 0, 0, 220))
        draw_obj.text((x_text, y_text), line, font=font, fill=(255, 255, 255, 255))
        y_text += line_height

    return np.array(img)


# --- MAIN VIDEO PROCESSING ---
def process_video(num_id):
    print(f"\nProducing Video #{num_id}...")

    slide_path = os.path.join(SLIDES_DIR, f"slide_{num_id}.png")
    script_path = os.path.join(SCRIPTS_DIR, f"script_{num_id}.txt")
    output_video_path = os.path.join(OUTPUT_DIR, f"video_{num_id}.mp4")
    audio_path = os.path.join(VOICES_DIR, f"voice_{num_id}.wav")

    if not os.path.exists(slide_path) or not os.path.exists(script_path):
        print(f"Skipping ID {num_id}: 'slide_{num_id}.png' or 'script_{num_id}.txt' not found")
        return

    with open(script_path, "r", encoding="utf-8") as f:
        full_text = f.read().strip()

    generate_audio(full_text, audio_path)

    audio_clip = AudioFileClip(audio_path)
    total_duration = audio_clip.duration

    slide_img = Image.open(slide_path).convert("RGB")
    video_width, video_height = slide_img.size
    slide_array = np.array(slide_img)

    # Subtitles use the original clean text (no TTS pause markers)
    phrases = split_text_into_phrases(full_text)

    total_words = len(full_text.split())
    time_per_word = total_duration / max(total_words, 1)

    phrase_frames = []
    phrase_times = []
    accumulated_time = 0.0
    for phrase in phrases:
        num_words = len(phrase.split())
        phrase_duration = num_words * time_per_word

        frame_with_text = draw_subtitle_on_slide(
            slide_array, phrase, SYSTEM_FONT, video_width, video_height
        )
        phrase_frames.append(frame_with_text)
        phrase_times.append((accumulated_time, accumulated_time + phrase_duration))
        accumulated_time += phrase_duration

    phrase_times.append((total_duration, total_duration))
    phrase_frames.append(slide_array)

    def make_frame(t):
        for i in range(len(phrase_times) - 1):
            if phrase_times[i][0] <= t < phrase_times[i][1]:
                return phrase_frames[i]
        return phrase_frames[-1]

    final_video = VideoClip(make_frame, duration=total_duration).set_audio(audio_clip)

    print("Exporting MP4...")
    final_video.write_videofile(
        output_video_path,
        fps=30,
        codec="libx264",
        audio_codec="aac",
        ffmpeg_params=["-pix_fmt", "yuv420p", "-movflags", "+faststart"],
        logger=None,
    )

    audio_clip.close()
    print(f"Video exported: {output_video_path}")


def concatenate_videos():
    files = sorted(
        [f for f in os.listdir(OUTPUT_DIR) if f.startswith("video_") and f.endswith(".mp4")],
        key=lambda f: int(re.search(r'video_(\d+)', f).group(1)),
    )

    if not files:
        print("No videos in 'output/' folder to concatenate.")
        return

    print(f"\nConcatenating {len(files)} videos...")

    clips = []
    for file in files:
        path = os.path.join(OUTPUT_DIR, file)
        clip = VideoFileClip(path)
        clips.append(clip)
        print(f"   + {file}")

    concatenated_video = concatenate_videoclips(clips, method="compose")
    output_path = os.path.join(BASE_DIR, "final_video.mp4")
    print("Generating final concatenated video...")
    concatenated_video.write_videofile(
        output_path,
        fps=30,
        codec="libx264",
        audio_codec="aac",
        ffmpeg_params=["-pix_fmt", "yuv420p", "-movflags", "+faststart"],
        logger=None,
    )

    for clip in clips:
        clip.close()

    print(f"Final video exported: {output_path}")


def detect_video_count():
    max_id = 0
    if not os.path.exists(SLIDES_DIR):
        return 0
    for file in os.listdir(SLIDES_DIR):
        match = re.match(r'slide_(\d+)\.png', file)
        if match:
            num = int(match.group(1))
            script_path = os.path.join(SCRIPTS_DIR, f"script_{num}.txt")
            if os.path.exists(script_path):
                max_id = max(max_id, num)
    return max_id


if __name__ == "__main__":
    os.makedirs(SLIDES_DIR, exist_ok=True)
    os.makedirs(SCRIPTS_DIR, exist_ok=True)
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(VOICES_DIR, exist_ok=True)

    _validate_provider()

    if len(sys.argv) > 1 and sys.argv[1] == "--concat":
        concatenate_videos()
    else:
        VIDEO_COUNT = detect_video_count()
        print(f"Detected {VIDEO_COUNT} slide/script pairs to process.")

        if VIDEO_COUNT == 0:
            print("No slide_N.png + script_N.txt pairs found in folders.")
        else:
            for i in range(1, VIDEO_COUNT + 1):
                try:
                    process_video(i)
                except Exception as e:
                    print(f"Error processing index #{i}: {e}")

            concatenate_videos()

    print("\nAutomation completed!")

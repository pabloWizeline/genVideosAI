import os
import re
import sys
import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro
from PIL import Image, ImageDraw, ImageFont
from moviepy.editor import ImageClip, AudioFileClip, VideoFileClip, CompositeVideoClip, concatenate_videoclips

# --- PATH CONFIGURATION ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SLIDES_DIR = os.path.join(BASE_DIR, "slides")
SCRIPTS_DIR = os.path.join(BASE_DIR, "scripts")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
VOICES_DIR = os.path.join(BASE_DIR, "voices")

# --- AUTO DETECT SYSTEM FONT (Mac / Linux) ---
FONT_CANDIDATES = [
    # macOS
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Supplemental/Helvetica.ttc",
    "/Library/Fonts/Arial Bold.ttf",
    # Linux
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
]

SYSTEM_FONT = None
for font in FONT_CANDIDATES:
    if os.path.exists(font):
        SYSTEM_FONT = font
        break

if SYSTEM_FONT is None:
    print("Error: No bold system font found.")
    print("   Install fonts-liberation (Linux) or use Arial (macOS).")
    sys.exit(1)

print(f"Using font: {SYSTEM_FONT}")

# --- AI VOICE MODEL ---
MODEL_ONNX = os.path.join(BASE_DIR, "kokoro-v1.0.onnx")
VOICES_BIN = os.path.join(BASE_DIR, "voices-v1.0.bin")

if not os.path.exists(MODEL_ONNX) or not os.path.exists(VOICES_BIN):
    print("Error: Model files missing from project folder.")
    print("   Run: python3 install.py")
    print("   Or download manually from:")
    print("   https://github.com/thewh1teagle/kokoro-onnx/releases")
    sys.exit(1)

print("Loading AI voice model...")
kokoro = Kokoro(MODEL_ONNX, VOICES_BIN)
VOICE_ENGLISH = "am_adam"


def split_text_into_phrases(text):
    phrases = re.split(r'(?<=[.?!,])\s+', text)
    return [p.strip() for p in phrases if p.strip()]


def draw_subtitle_on_image(slide_path, phrase_text, font_path):
    img = Image.open(slide_path).convert("RGBA")
    width, height = img.size

    text_layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(text_layer)

    font = ImageFont.truetype(font_path, 30)

    max_text_width = int(width * 0.85)

    words = phrase_text.split()
    lines = []
    current_line = ""
    for word in words:
        test = f"{current_line} {word}".strip()
        bbox_test = draw.textbbox((0, 0), test, font=font)
        if (bbox_test[2] - bbox_test[0]) > max_text_width and current_line:
            lines.append(current_line)
            current_line = word
        else:
            current_line = test
    if current_line:
        lines.append(current_line)

    line_height = font.getmetrics()[1] + 4
    total_text_height = line_height * len(lines)

    y_start = height - 80 - total_text_height

    y_text = y_start
    for line in lines:
        bbox_line = draw.textbbox((0, 0), line, font=font)
        line_width = bbox_line[2] - bbox_line[0]
        x_text = (width - line_width) // 2
        for dx in range(-2, 3):
            for dy in range(-2, 3):
                draw.text((x_text + dx, y_text + dy), line, font=font, fill=(0, 0, 0, 220))
        draw.text((x_text, y_text), line, font=font, fill=(255, 255, 255, 255))
        y_text += line_height

    final_img = Image.alpha_composite(img, text_layer).convert("RGB")
    return np.array(final_img)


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

    print("Generating English voice synthesis...")
    samples, sample_rate = kokoro.create(full_text, voice=VOICE_ENGLISH, speed=1.0, lang="en-us")
    sf.write(audio_path, samples, sample_rate)
    print(f"Voice saved: {audio_path}")

    audio_clip = AudioFileClip(audio_path)
    total_duration = audio_clip.duration

    phrases = split_text_into_phrases(full_text)
    phrase_clips = []

    total_words = len(full_text.split())
    time_per_word = total_duration / max(total_words, 1)

    accumulated_time = 0.0
    for phrase in phrases:
        num_words = len(phrase.split())
        phrase_duration = num_words * time_per_word

        frame_with_text = draw_subtitle_on_image(slide_path, phrase, SYSTEM_FONT)

        phrase_clip = ImageClip(frame_with_text).set_duration(phrase_duration).set_start(accumulated_time)
        phrase_clips.append(phrase_clip)

        accumulated_time += phrase_duration

    final_video = CompositeVideoClip(phrase_clips).set_audio(audio_clip).set_duration(total_duration)

    print("Exporting MP4...")
    final_video.write_videofile(
        output_video_path,
        fps=30,
        codec="libx264",
        audio_codec="aac",
        ffmpeg_params=["-pix_fmt", "yuv420p", "-movflags", "+faststart"],
        logger=None
    )

    audio_clip.close()
    print(f"Video exported: {output_video_path}")


def concatenate_videos():
    files = sorted(
        [f for f in os.listdir(OUTPUT_DIR) if f.startswith("video_") and f.endswith(".mp4")],
        key=lambda f: int(re.search(r'video_(\d+)', f).group(1))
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
        logger=None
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

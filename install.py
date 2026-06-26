#!/usr/bin/env python3
"""
Automatic installer for genVideosAI
Downloads AI models, installs dependencies and verifies environment.
"""

import os
import sys
import subprocess
import urllib.request
import shutil

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

MODEL_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx"
VOICES_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin"
MODEL_FILE = os.path.join(BASE_DIR, "kokoro-v1.0.onnx")
VOICES_FILE = os.path.join(BASE_DIR, "voices-v1.0.bin")


def reporthook(count, block_size, total_size):
    percent = int(count * block_size * 100 / total_size)
    percent = min(percent, 100)
    bar = "#" * (percent // 5) + "-" * (20 - percent // 5)
    sys.stdout.write(f"\r   [{bar}] {percent}%")
    sys.stdout.flush()


def download_file(url, destination):
    filename = os.path.basename(destination)
    print(f"Downloading {filename}...")
    try:
        urllib.request.urlretrieve(url, destination, reporthook=reporthook)
        print(f"\n{filename} downloaded successfully.")
        return True
    except Exception as e:
        print(f"\nError downloading {filename}: {e}")
        return False


def check_ffmpeg():
    if shutil.which("ffmpeg"):
        print("ffmpeg found.")
        return True
    print("ffmpeg not found.")
    print("   Install with: brew install ffmpeg")
    return False


def install_dependencies():
    print("\nInstalling Python dependencies...")
    req_file = os.path.join(BASE_DIR, "requirements.txt")
    if not os.path.exists(req_file):
        print("Error: requirements.txt not found")
        return False
    result = subprocess.run(
        [sys.executable, "-m", "pip", "install", "-r", req_file],
        capture_output=True,
        text=True,
    )
    if result.returncode == 0:
        print("Dependencies installed successfully.")
        return True
    else:
        print(f"Error installing dependencies:\n{result.stderr}")
        return False


def create_folders():
    folders = ["slides", "scripts", "output", "voices"]
    for folder in folders:
        path = os.path.join(BASE_DIR, folder)
        if not os.path.exists(path):
            os.makedirs(path)
            print(f"   Created: {folder}/")
        else:
            print(f"   Exists: {folder}/")
    print("Project folders verified.")


def main():
    print("=" * 60)
    print("   INSTALLER - genVideosAI")
    print("=" * 60)

    # 1. ffmpeg
    print("\n[1/4] Checking ffmpeg...")
    check_ffmpeg()

    # 2. Python dependencies
    print("\n[2/4] Installing Python dependencies...")
    install_dependencies()

    # 3. AI models
    print("\n[3/4] Downloading AI models...")
    if os.path.exists(MODEL_FILE) and os.path.exists(VOICES_FILE):
        print("Models already exist. Skipping download.")
    else:
        if not download_file(MODEL_URL, MODEL_FILE):
            print("Try downloading manually:")
            print(f"   curl -L -o {MODEL_FILE} {MODEL_URL}")
        if not download_file(VOICES_URL, VOICES_FILE):
            print("Try downloading manually:")
            print(f"   curl -L -o {VOICES_FILE} {VOICES_URL}")

    # 4. Folders
    print("\n[4/4] Creating project folders...")
    create_folders()

    # Summary
    print("\n" + "=" * 60)
    models_ok = os.path.exists(MODEL_FILE) and os.path.exists(VOICES_FILE)
    if models_ok and shutil.which("ffmpeg"):
        print("Installation completed successfully!")
    else:
        print("Partial installation. Check warnings above.")
    print("=" * 60)
    print("\nUsage:")
    print("   python3 generator.py          # Generate all videos")
    print("   python3 generator.py --concat # Only concatenate videos")
    print()


if __name__ == "__main__":
    main()

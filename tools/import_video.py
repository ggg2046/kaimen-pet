"""Build the local desktop pet assets from the original video."""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path, help="Path to the original MP4")
    args = parser.parse_args()
    video = args.video.resolve()
    if not video.is_file():
        parser.error(f"Video file not found: {video}")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        parser.error("Install FFmpeg and make sure ffmpeg is on PATH.")

    assets = ROOT / "assets"
    assets.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=assets) as temporary:
        staging = Path(temporary)
        filters = "fps=8,scale=480:640:flags=lanczos"

        def extract(*arguments):
            subprocess.run([ffmpeg, "-nostdin", "-v", "error", *arguments], check=True)

        extract("-i", str(video), "-t", "5.8", "-vf", filters, "-an", str(staging / "door_%03d.png"))
        extract("-ss", "5.125", "-i", str(video), "-vf", filters, "-an", str(staging / "frame_%03d.png"))
        extract("-i", str(video), "-map", "0:a:0", "-c:a", "pcm_s16le", str(staging / "source-audio.wav"))
        if len(list(staging.glob("door_*.png"))) < 41 or len(list(staging.glob("frame_*.png"))) != 125:
            parser.error("This project expects the original 20.7-second animation.")
        subprocess.run([sys.executable, str(ROOT / "tools" / "process_frames.py"), str(staging)], check=True)

        target = assets / "hd"
        target.mkdir(exist_ok=True)
        ready = target / ".ready"
        ready.unlink(missing_ok=True)
        for path in staging.iterdir():
            path.replace(target / path.name)
        ready.write_text("480x640\n", encoding="utf-8")
    print("Assets ready. Run python pet.py to start the desktop pet.")


if __name__ == "__main__":
    main()

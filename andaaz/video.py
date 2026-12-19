"""Everything done with ffmpeg: converting, cutting clips, picking sharp stills."""
import subprocess
from pathlib import Path

from PIL import Image, ImageFilter, ImageStat


def run(*cmd):
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout


def length(video):
    return float(run("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)))


def convert(video, out, height, *more):
    run("ffmpeg", "-y", "-loglevel", "error", "-i", str(video), "-vf", f"scale=-2:'trunc(min({height},ih)/2)*2'",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", *more, str(out))


def cut_audio(video, start, end, out):
    run("ffmpeg", "-y", "-loglevel", "error", "-ss", str(start), "-i", str(video), "-t", str(end - start),
        "-vn", "-ac", "1", "-ar", "16000", str(out))


def cut_clip(video, start, end, out):
    run("ffmpeg", "-y", "-loglevel", "error", "-ss", str(start), "-i", str(video), "-t", str(end - start),
        "-vf", "scale=-2:480", "-r", "10", "-c:v", "libx264", "-crf", "26", "-c:a", "aac", str(out))


def photo(video, t, out):
    run("ffmpeg", "-y", "-loglevel", "error", "-ss", str(t), "-i", str(video), "-frames:v", "1", "-q:v", "3", str(out))


def sharpest(video, a, b, folder):
    """Best of each third of the window, so stills cover before, during and after."""
    run("ffmpeg", "-y", "-loglevel", "error", "-ss", str(a), "-i", str(video), "-t", str(b - a),
        "-vf", "fps=4", "-q:v", "3", f"{folder}/f%03d.jpg")
    files = sorted(Path(folder).glob("f*.jpg"))

    def score(p):
        return ImageStat.Stat(Image.open(p).convert("L").filter(ImageFilter.FIND_EDGES)).var[0]
    n = max(1, len(files) // 3)
    return [max(files[i:i + n], key=score) for i in range(0, n * 3, n) if files[i:i + n]]

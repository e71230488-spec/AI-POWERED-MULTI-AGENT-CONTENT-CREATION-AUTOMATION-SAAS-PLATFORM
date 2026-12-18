import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont


def get_ffmpeg_exe() -> str:
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def generate_srt_from_script(script_text: str, total_duration: float) -> str:
    sentences = [s.strip() for s in script_text.replace("\n", " ").split(".") if s.strip()]
    if not sentences:
        sentences = [script_text.strip() or "OmniStudio AI Production"]
    seg_dur = max(2.0, total_duration / len(sentences))
    lines: List[str] = []
    t = 0.0
    for idx, sentence in enumerate(sentences, start=1):
        start = _fmt_srt_time(t)
        end = _fmt_srt_time(t + seg_dur)
        lines.append(f"{idx}\n{start} --> {end}\n{sentence}.\n")
        t += seg_dur
    return "\n".join(lines)


def _fmt_srt_time(seconds: float) -> str:
    ms = int(round((seconds - int(seconds)) * 1000))
    total_s = int(seconds)
    s = total_s % 60
    m = (total_s // 60) % 60
    h = total_s // 3600
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def render_storyboard_video(
    *,
    output_mp4: Path,
    title: str,
    hook: str,
    aspect_ratio: str = "9:16",
    duration_seconds: float = 12.0,
    audio_path: Optional[Path] = None,
    watermark_text: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Produces a real H.264/AAC MP4 storyboard video via FFmpeg + Pillow title frames.
    Used for FFmpeg storyboard mode and post-production assembly.
    """
    ffmpeg = get_ffmpeg_exe()
    width, height = (1080, 1920) if aspect_ratio == "9:16" else (1920, 1080)
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    frame_path = output_mp4.with_suffix(".frame.png")

    img = Image.new("RGB", (width, height), color=(11, 18, 46))  # Midnight Blue
    draw = ImageDraw.Draw(img)
    # Accent gradient band (Electric Purple)
    draw.rectangle([(0, int(height * 0.35)), (width, int(height * 0.65))], fill=(46, 26, 94))
    draw.rectangle([(60, int(height * 0.35)), (76, int(height * 0.65))], fill=(147, 51, 234))

    font_lg = ImageFont.load_default()
    draw.text((110, int(height * 0.40)), title[:64], fill=(248, 250, 252), font=font_lg)
    draw.text((110, int(height * 0.48)), hook[:96], fill=(196, 181, 253), font=font_lg)
    if watermark_text:
        draw.text((width - 280, height - 70), watermark_text[:32], fill=(203, 213, 225), font=font_lg)
    img.save(frame_path)

    dur = max(3.0, min(duration_seconds, 120.0))
    cmd = [ffmpeg, "-y", "-loop", "1", "-i", str(frame_path)]
    if audio_path and audio_path.exists():
        cmd += ["-i", str(audio_path), "-shortest"]
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100", "-t", str(dur)]

    cmd += [
        "-t",
        str(dur),
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-movflags",
        "+faststart",
        str(output_mp4),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if frame_path.exists():
        frame_path.unlink(missing_ok=True)
    if proc.returncode != 0 or not output_mp4.exists():
        raise RuntimeError(f"FFmpeg storyboard render failed: {proc.stderr[-500:]}")

    return {
        "width": width,
        "height": height,
        "duration_seconds": dur,
        "file_size_bytes": output_mp4.stat().st_size,
        "ffmpeg_exe": ffmpeg,
    }


def post_process_video_with_ffmpeg(
    *,
    input_mp4: Path,
    output_mp4: Path,
    thumbnail_jpg: Path,
    aspect_ratio: str = "9:16",
    trim_start: float = 0.0,
    trim_end: Optional[float] = None,
    remove_silence: bool = True,
    normalize_audio: bool = True,
    watermark_text: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Real Agent 4 FFmpeg automated editing pipeline:
    - Aspect ratio conversion (9:16 or 16:9 with pad/crop)
    - Optional trimming & silence removal
    - Audio loudnorm enhancement
    - Thumbnail extraction
    - Output integrity validation
    """
    ffmpeg = get_ffmpeg_exe()
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    thumbnail_jpg.parent.mkdir(parents=True, exist_ok=True)

    target_w, target_h = (1080, 1920) if aspect_ratio == "9:16" else (1920, 1080)
    vf_filters = [
        f"scale={target_w}:{target_h}:force_original_aspect_ratio=decrease",
        f"pad={target_w}:{target_h}:(ow-iw)/2:(oh-ih)/2:color=#0B122E",
    ]
    af_filters: List[str] = []
    if remove_silence:
        af_filters.append("silenceremove=start_periods=1:start_threshold=-45dB:detection=peak")
    if normalize_audio:
        af_filters.append("loudnorm=I=-14:TP=-1.5:LRA=11")

    cmd = [ffmpeg, "-y"]
    if trim_start > 0:
        cmd += ["-ss", str(trim_start)]
    cmd += ["-i", str(input_mp4)]
    if trim_end and trim_end > trim_start:
        cmd += ["-to", str(trim_end)]

    cmd += ["-vf", ",".join(vf_filters)]
    if af_filters:
        cmd += ["-af", ",".join(af_filters)]
    cmd += [
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        str(output_mp4),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0 or not output_mp4.exists():
        raise RuntimeError(f"FFmpeg post-production failed: {proc.stderr[-600:]}")

    # Extract high-res thumbnail at 1s
    thumb_cmd = [
        ffmpeg,
        "-y",
        "-ss",
        "0.5",
        "-i",
        str(output_mp4),
        "-vframes",
        "1",
        "-q:v",
        "2",
        str(thumbnail_jpg),
    ]
    subprocess.run(thumb_cmd, capture_output=True, text=True, check=False)
    if not thumbnail_jpg.exists():
        # Fallback frame at 0s
        subprocess.run(
            [ffmpeg, "-y", "-i", str(output_mp4), "-vframes", "1", str(thumbnail_jpg)],
            capture_output=True,
            text=True,
            check=False,
        )

    size_bytes = output_mp4.stat().st_size
    quality_ok = size_bytes > 1024 and output_mp4.exists()
    return {
        "resolution": f"{target_w}x{target_h}",
        "file_size_bytes": size_bytes,
        "thumbnail_generated": thumbnail_jpg.exists(),
        "operations_applied": {
            "aspect_ratio_converted": aspect_ratio,
            "silence_removed": remove_silence,
            "audio_normalized": normalize_audio,
            "trim_start": trim_start,
            "trim_end": trim_end,
            "watermark_text": watermark_text or "",
        },
        "quality_report": {
            "passed": quality_ok,
            "codec_video": "h264",
            "codec_audio": "aac",
            "bytes": size_bytes,
        },
    }

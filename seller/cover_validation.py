import re
import subprocess
import tempfile
from pathlib import Path

from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError


def validate_cover(upload):
    """Проверяет обложку до 100 МБ: допустимое изображение или читаемое видео не длиннее 30 секунд."""
    if upload.size > 100 * 1024 * 1024:
        raise ValidationError("Обложка должна быть не больше 100 МБ.")
    extension = Path(upload.name).suffix.lower()
    try:
        if extension in (".jpg", ".jpeg", ".png", ".webp"):
            try:
                with Image.open(upload) as image:
                    if image.format not in ("JPEG", "PNG", "WEBP"):
                        raise ValidationError("Выберите изображение JPG, PNG или WebP.")
                    image.verify()
            except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
                raise ValidationError("Не удалось прочитать изображение обложки.") from exc
            return "image"
        if extension not in (".mp4", ".webm"):
            raise ValidationError("Поддерживаются JPG, PNG, WebP и видео MP4 или WebM.")

        import imageio_ffmpeg

        with tempfile.TemporaryDirectory(prefix="cover-check-") as directory:
            video_path = Path(directory) / ("cover" + extension)
            with video_path.open("wb") as destination:
                for chunk in upload.chunks():
                    destination.write(chunk)
            try:
                result = subprocess.run(
                    [imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin", "-hide_banner",
                     "-protocol_whitelist", "file,pipe", "-i", str(video_path),
                     "-map", "0:v:0", "-map", "0:a?", "-c", "copy", "-t", "31",
                     "-progress", "pipe:1", "-f", "null", "-"],
                    capture_output=True, timeout=30, check=False,
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise ValidationError("Не удалось проверить видео. Попробуйте другой файл.") from exc
        report = result.stderr.decode("utf-8", errors="replace")
        duration = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", report)
        if result.returncode or not duration or not re.search(r"Video: (h264|vp8|vp9|av1)\b", report):
            raise ValidationError("Видео не читается. Используйте MP4 (H.264) или WebM (VP8/VP9/AV1).")
        hours, minutes, seconds = map(float, duration.groups())
        length = hours * 3600 + minutes * 60 + seconds
        times = re.findall(rb"out_time_us=(\d+)", result.stdout)
        if length <= 0 or length > 30 or any(int(t) > 30_000_000 for t in times):
            raise ValidationError("Длительность видео должна быть не больше 30 секунд.")
        return "video"
    finally:
        # Проверка прочитала файл; возвращаем указатель в начало для последующего сохранения.
        upload.seek(0)

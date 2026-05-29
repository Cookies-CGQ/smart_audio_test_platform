from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Literal


@dataclass
class AudioActionResult:
    ok: bool
    path: str | None = None
    duration_sec: float = 0.0
    error: str | None = None
    skipped: bool = False


def play_audio(path: str | None, output_device: str | None = None, volume: int = 80, play_count: int = 1) -> AudioActionResult:
    """Play an audio file and report failures explicitly.

    Missing/unbound audio is treated as a skipped playback so record-only/manual
    workflows can still run. A configured but missing/unreadable file is an error.
    """
    if not path:
        return AudioActionResult(ok=True, skipped=True, error="未绑定音频文件，跳过播放")
    audio_path = Path(path)
    if not audio_path.exists():
        return AudioActionResult(ok=False, path=str(audio_path), error=f"音频文件不存在：{audio_path}")
    play_count = max(int(play_count or 1), 1)
    volume_factor = max(min(volume or 100, 100), 0) / 100.0
    try:
        import sounddevice as sd
        import soundfile as sf

        data, samplerate = sf.read(str(audio_path), dtype="float32", always_2d=True)
        duration = len(data) / float(samplerate) * play_count
        data = data * volume_factor
        device = _resolve_device(output_device)
        for _ in range(play_count):
            sd.play(data, samplerate=samplerate, device=device, blocking=True)
        return AudioActionResult(ok=True, path=str(audio_path), duration_sec=duration)
    except Exception as exc:
        return AudioActionResult(ok=False, path=str(audio_path), error=f"音频播放失败：{exc}")


def record_audio(path: str, duration_sec: float, input_device: str | None = None, samplerate: int = 16000, channels: int = 1) -> AudioActionResult:
    if duration_sec <= 0:
        return AudioActionResult(ok=True, skipped=True, error="录音时长为 0，跳过录音")
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        import sounddevice as sd
        import soundfile as sf

        device = _resolve_device(input_device)
        data = sd.rec(int(duration_sec * samplerate), samplerate=samplerate, channels=channels, dtype="float32", device=device)
        sd.wait()
        sf.write(str(out_path), data, samplerate)
        return AudioActionResult(ok=True, path=str(out_path), duration_sec=duration_sec)
    except Exception as exc:
        err_path = out_path.with_suffix(".record_error.txt")
        err_path.write_text(f"录音失败：{exc}", encoding="utf-8")
        return AudioActionResult(ok=False, path=None, duration_sec=duration_sec, error=f"录音失败：{exc}")


def record_and_play_audio(
    record_path: str,
    audio_path: str | None,
    duration_sec: float,
    input_device: str | None = None,
    output_device: str | None = None,
    volume: int = 80,
    play_count: int = 1,
    mode: Literal["before_play", "simultaneous"] = "before_play",
    lead_in_sec: float = 0.3,
) -> AudioActionResult:
    """Record while playing audio.

    - before_play: recording starts first, then playback starts after lead_in_sec.
    - simultaneous: recording and playback start together.

    Implementation uses sounddevice.playrec so input/output are synchronized as far
    as the host audio stack allows. If no audio is bound, it records only.
    """
    if duration_sec <= 0:
        return AudioActionResult(ok=True, skipped=True, error="录音时长为 0，跳过录音")

    out_path = Path(record_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        import numpy as np
        import sounddevice as sd
        import soundfile as sf

        input_dev = _resolve_device(input_device)
        output_dev = _resolve_device(output_device)
        samplerate = 16000
        output_channels = 1
        record_channels = 1
        playback = None
        audio_duration = 0.0

        if audio_path:
            src = Path(audio_path)
            if not src.exists():
                return AudioActionResult(ok=False, error=f"音频文件不存在：{src}")
            playback, file_samplerate = sf.read(str(src), dtype="float32", always_2d=True)
            samplerate = int(file_samplerate)
            playback = playback * (max(min(volume or 100, 100), 0) / 100.0)
            play_count = max(int(play_count or 1), 1)
            if play_count > 1:
                playback = np.concatenate([playback for _ in range(play_count)], axis=0)
            audio_duration = len(playback) / float(samplerate)
            output_channels = max(int(playback.shape[1]), 1)

        lead_samples = int(max(lead_in_sec if mode == "before_play" else 0.0, 0.0) * samplerate)
        min_duration = audio_duration + (lead_samples / float(samplerate))
        total_duration = max(float(duration_sec), min_duration)
        total_samples = max(int(total_duration * samplerate), 1)

        if playback is None:
            # record-only fallback with selected input device
            data = sd.rec(total_samples, samplerate=samplerate, channels=record_channels, dtype="float32", device=input_dev)
            sd.wait()
            sf.write(str(out_path), data, samplerate)
            return AudioActionResult(ok=True, path=str(out_path), duration_sec=total_duration, skipped=True, error="未绑定音频文件，仅执行录音")

        output = np.zeros((total_samples, output_channels), dtype="float32")
        start = min(lead_samples, total_samples)
        end = min(start + len(playback), total_samples)
        if end > start:
            source = playback[: end - start]
            if source.shape[1] < output_channels:
                source = np.repeat(source[:, :1], output_channels, axis=1)
            output[start:end, : source.shape[1]] = source[:, :output_channels]

        data = sd.playrec(
            output,
            samplerate=samplerate,
            channels=record_channels,
            dtype="float32",
            device=(input_dev, output_dev),
            blocking=True,
        )
        sf.write(str(out_path), data, samplerate)
        return AudioActionResult(ok=True, path=str(out_path), duration_sec=total_duration)
    except Exception as exc:
        err_path = out_path.with_suffix(".record_error.txt")
        err_path.write_text(f"播放并录音失败：{exc}", encoding="utf-8")
        return AudioActionResult(ok=False, path=None, duration_sec=duration_sec, error=f"播放并录音失败：{exc}")


def _resolve_device(value: str | None) -> int | str | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except ValueError:
        return value

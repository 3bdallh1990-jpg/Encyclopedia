#!/usr/bin/env python3
"""Generate fully diacritized Arabic TTS audio segments + word/sentence timings + WebVTT.

Outputs:
  - promo-video/audio/01_intro.mp3 .. 05_pdf_library_outro.mp3 (normalized -16 LUFS, 48kHz)
  - promo-video/audio/timings.json (exact per-scene and per-sentence start/end timestamps)
  - promo-video/audio/subtitles-ar.vtt (full WebVTT synchronized to the final concatenated timeline)

Zero music. Ready for 1-command human voiceover swap via `promo-video/replace_voiceover.py`.
"""
from __future__ import annotations

import asyncio
import json
import pathlib
import subprocess
import sys
import tempfile

import edge_tts

ROOT = pathlib.Path(__file__).resolve().parent
SCRIPT_PATH = ROOT / "voiceover_script.json"
AUDIO_DIR = ROOT / "audio"


def ffprobe_duration(path: pathlib.Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    return float(out)


def fmt_vtt_ts(sec: float) -> str:
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}"


def split_caption_lines(text: str, max_chars: int = 62) -> list[str]:
    words = text.split()
    chunks: list[str] = []
    cur: list[str] = []
    cur_len = 0
    for w in words:
        # Approximate visible width excluding diacritics
        vis_w = len([c for c in w if not ("\u064b" <= c <= "\u065f" or c == "\u0670")])
        if cur and cur_len + 1 + vis_w > max_chars:
            chunks.append(" ".join(cur))
            cur = [w]
            cur_len = vis_w
        else:
            cur.append(w)
            cur_len += (1 if cur_len else 0) + vis_w
    if cur:
        chunks.append(" ".join(cur))
    return chunks


async def synth_sentence(text: str, out_mp3: pathlib.Path, voice: str, rate: str, pitch: str) -> None:
    comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
    await comm.save(str(out_mp3))


def make_silence(dur: float, out_wav: pathlib.Path) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono",
            "-t", f"{dur:.3f}",
            "-c:a", "pcm_s16le", str(out_wav),
        ],
        check=True,
    )


def to_clean_wav(in_file: pathlib.Path, out_wav: pathlib.Path) -> None:
    # Trim excessive leading/trailing dead air from TTS while keeping natural breath
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(in_file),
            "-af", "silenceremove=start_periods=1:start_duration=0.05:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_duration=0.05:start_threshold=-45dB,areverse,aresample=48000",
            "-ac", "1", "-ar", "48000", "-c:a", "pcm_s16le",
            str(out_wav),
        ],
        check=True,
    )


def normalize_to_mp3(in_wav: pathlib.Path, out_mp3: pathlib.Path, target_lufs: float = -16.0) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(in_wav),
            "-af", f"loudnorm=I={target_lufs}:TP=-1.5:LRA=11",
            "-ac", "1", "-ar", "48000", "-b:a", "160k",
            str(out_mp3),
        ],
        check=True,
    )


async def main() -> None:
    cfg = json.loads(SCRIPT_PATH.read_text(encoding="utf-8"))
    voice_cfg = cfg["voice"]
    voice = voice_cfg["name"]
    rate = voice_cfg["rate"]
    pitch = voice_cfg["pitch"]
    target_lufs = float(voice_cfg.get("target_lufs", -16.0))

    # Guardrail: verify zero forbidden terms in voiceover text
    forbidden = cfg.get("forbidden_terms", [])
    for sc in cfg["scenes"]:
        for sent in sc["sentences"]:
            for bad in forbidden:
                if bad in sent["text"]:
                    raise SystemExit(f"FORBIDDEN TERM {bad!r} found in scene {sc['slug']}!")

    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    timings = {
        "version": cfg["version"],
        "voice": voice,
        "rate": rate,
        "scenes": [],
        "subtitles": [],
        "total_duration": 0.0,
    }

    global_cursor = 0.0

    with tempfile.TemporaryDirectory(prefix="promo_tts_") as tmp:
        tmp_dir = pathlib.Path(tmp)
        for sc in cfg["scenes"]:
            slug = sc["slug"]
            lead_in = float(sc.get("lead_in_sec", 0.6))
            tail_out = float(sc.get("tail_out_sec", 0.8))

            parts: list[pathlib.Path] = []
            lead_wav = tmp_dir / f"{slug}_lead.wav"
            make_silence(lead_in, lead_wav)
            parts.append(lead_wav)

            scene_local_cursor = lead_in
            sent_records = []

            for idx, sent in enumerate(sc["sentences"]):
                raw_mp3 = tmp_dir / f"{slug}_s{idx:02d}_raw.mp3"
                clean_wav = tmp_dir / f"{slug}_s{idx:02d}.wav"
                await synth_sentence(sent["text"], raw_mp3, voice, rate, pitch)
                to_clean_wav(raw_mp3, clean_wav)
                dur = ffprobe_duration(clean_wav)

                s_start_local = scene_local_cursor
                s_end_local = scene_local_cursor + dur
                s_start_global = global_cursor + s_start_local
                s_end_global = global_cursor + s_end_local

                parts.append(clean_wav)
                pause_after = float(sent.get("pause_after", 0.55))
                if idx < len(sc["sentences"]) - 1 and pause_after > 0:
                    p_wav = tmp_dir / f"{slug}_p{idx:02d}.wav"
                    make_silence(pause_after, p_wav)
                    parts.append(p_wav)
                    scene_local_cursor = s_end_local + pause_after
                else:
                    scene_local_cursor = s_end_local

                # Split subtitle captions proportionally across sentence duration
                chunks = split_caption_lines(sent["text"], max_chars=58)
                total_w = sum(max(1, len(c)) for c in chunks)
                c_cur = s_start_global
                for ci, ch_txt in enumerate(chunks):
                    frac = max(1, len(ch_txt)) / total_w
                    c_end = s_end_global if ci == len(chunks) - 1 else (c_cur + dur * frac)
                    timings["subtitles"].append({
                        "start": round(c_cur, 3),
                        "end": round(c_end, 3),
                        "text": ch_txt,
                        "scene": slug,
                    })
                    c_cur = c_end

                sent_records.append({
                    "index": idx,
                    "shot": sent["shot"],
                    "text": sent["text"],
                    "local_start": round(s_start_local, 3),
                    "local_end": round(s_end_local, 3),
                    "global_start": round(s_start_global, 3),
                    "global_end": round(s_end_global, 3),
                    "duration": round(dur, 3),
                    "pause_after": pause_after,
                })

            tail_wav = tmp_dir / f"{slug}_tail.wav"
            make_silence(tail_out, tail_wav)
            parts.append(tail_wav)

            concat_list = tmp_dir / f"{slug}_concat.txt"
            concat_list.write_text("\n".join(f"file '{p}'" for p in parts), encoding="utf-8")
            scene_wav = tmp_dir / f"{slug}_full.wav"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-v", "error",
                    "-f", "concat", "-safe", "0", "-i", str(concat_list),
                    "-c:a", "pcm_s16le", str(scene_wav),
                ],
                check=True,
            )

            out_mp3 = AUDIO_DIR / f"{slug}.mp3"
            normalize_to_mp3(scene_wav, out_mp3, target_lufs=target_lufs)
            actual_dur = ffprobe_duration(out_mp3)

            timings["scenes"].append({
                "id": sc["id"],
                "slug": slug,
                "chapter_num": sc["chapter_num"],
                "chapter_label": sc["chapter_label"],
                "chapter_full_title": sc["chapter_full_title"],
                "audio_file": f"audio/{slug}.mp3",
                "global_start": round(global_cursor, 3),
                "global_end": round(global_cursor + actual_dur, 3),
                "duration": round(actual_dur, 3),
                "sentences": sent_records,
            })
            print(f"✓ {slug}.mp3 — {actual_dur:.2f}s ({len(sent_records)} sentences)")
            global_cursor += actual_dur

    timings["total_duration"] = round(global_cursor, 3)
    (AUDIO_DIR / "timings.json").write_text(
        json.dumps(timings, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    # Write WebVTT
    vtt_lines = ["WEBVTT", ""]
    for i, cue in enumerate(timings["subtitles"], 1):
        vtt_lines.append(str(i))
        vtt_lines.append(f"{fmt_vtt_ts(cue['start'])} --> {fmt_vtt_ts(cue['end'])}")
        vtt_lines.append(cue["text"])
        vtt_lines.append("")
    (AUDIO_DIR / "subtitles-ar.vtt").write_text("\n".join(vtt_lines), encoding="utf-8")

    mins = int(global_cursor // 60)
    secs = global_cursor % 60
    print(f"\nTOTAL NARRATION DURATION: {global_cursor:.2f}s ({mins:02d}:{secs:05.2f}) | {len(timings['subtitles'])} VTT cues")


if __name__ == "__main__":
    asyncio.run(main())

#!/usr/bin/env python3
"""Replace AI TTS narration with human-recorded audio segments in one command.

Supports replacing ALL 5 scenes from a directory or ANY subset of scenes:
  - 01_intro.(wav|mp3|m4a|flac)
  - 02_sharh_kabir.(wav|mp3|m4a|flac)
  - 03_shuruh_tatawwur.(wav|mp3|m4a|flac)
  - 04_terms_section.(wav|mp3|m4a|flac)
  - 05_pdf_library_outro.(wav|mp3|m4a|flac)

Examples:
  python3 promo-video/replace_voiceover.py --help
  python3 promo-video/replace_voiceover.py --input-dir ./my_recordings --dry-run
  python3 promo-video/replace_voiceover.py --input-dir ./my_recordings
  python3 promo-video/replace_voiceover.py --segment 02_sharh_kabir=/path/to/take2.wav
"""
from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent
SCRIPT_PATH = ROOT / "voiceover_script.json"
AUDIO_DIR = ROOT / "audio"
TIMINGS_PATH = AUDIO_DIR / "timings.json"
SUPPORTED_EXTS = (".wav", ".mp3", ".m4a", ".flac", ".ogg", ".aac")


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


def normalize_human_audio(src: pathlib.Path, dst_mp3: pathlib.Path, target_lufs: float = -16.0) -> None:
    """Clean gentle room rumble (highpass 75Hz), normalize to -16 LUFS, 48kHz mono MP3."""
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(src),
            "-af", f"highpass=f=75,loudnorm=I={target_lufs}:TP=-1.5:LRA=11",
            "-ac", "1", "-ar", "48000", "-b:a", "192k",
            str(dst_mp3),
        ],
        check=True,
    )


def discover_replacements(
    slugs: list[str],
    input_dir: pathlib.Path | None,
    explicit_segments: list[str],
) -> dict[str, pathlib.Path]:
    found: dict[str, pathlib.Path] = {}
    if input_dir is not None:
        if not input_dir.exists() or not input_dir.is_dir():
            raise SystemExit(f"Input directory does not exist: {input_dir}")
        for slug in slugs:
            for ext in SUPPORTED_EXTS:
                cand = input_dir / f"{slug}{ext}"
                if cand.exists():
                    found[slug] = cand
                    break

    for spec in explicit_segments:
        if "=" not in spec:
            raise SystemExit(f"Invalid --segment format (expected SLUG=PATH): {spec}")
        slug, raw_path = spec.split("=", 1)
        slug = slug.strip()
        p = pathlib.Path(raw_path).expanduser().resolve()
        if slug not in slugs:
            raise SystemExit(f"Unknown segment slug {slug!r}. Valid slugs: {', '.join(slugs)}")
        if not p.exists():
            raise SystemExit(f"Audio file not found for {slug}: {p}")
        found[slug] = p

    return found


def rescale_timings_for_new_durations(timings: dict, cfg: dict) -> dict:
    """Proportionally rescale each scene's sentence timings & WebVTT cues to match actual audio file lengths."""
    global_cursor = 0.0
    new_subs = []
    for sc in timings["scenes"]:
        slug = sc["slug"]
        mp3_path = ROOT / sc["audio_file"]
        old_dur = max(0.1, float(sc["duration"]))
        new_dur = ffprobe_duration(mp3_path)
        ratio = new_dur / old_dur

        sc["global_start"] = round(global_cursor, 3)
        sc["global_end"] = round(global_cursor + new_dur, 3)
        sc["duration"] = round(new_dur, 3)

        for sent in sc["sentences"]:
            sent["local_start"] = round(float(sent["local_start"]) * ratio, 3)
            sent["local_end"] = round(float(sent["local_end"]) * ratio, 3)
            sent["duration"] = round(float(sent["duration"]) * ratio, 3)
            sent["global_start"] = round(global_cursor + sent["local_start"], 3)
            sent["global_end"] = round(global_cursor + sent["local_end"], 3)

        # Rescale subtitles belonging to this scene
        old_sc_subs = [c for c in timings.get("subtitles", []) if c.get("scene") == slug]
        if old_sc_subs:
            old_base = float(old_sc_subs[0]["start"])
            # Use original scene start offset relative to old_dur
            orig_scene_start = old_base - (sc["sentences"][0]["local_start"] / ratio if sc["sentences"] else 0.0)
            for c in old_sc_subs:
                rel_s = max(0.0, float(c["start"]) - orig_scene_start) * ratio
                rel_e = max(rel_s + 0.1, float(c["end"]) - orig_scene_start) * ratio
                new_subs.append({
                    "start": round(global_cursor + rel_s, 3),
                    "end": round(global_cursor + rel_e, 3),
                    "text": c["text"],
                    "scene": slug,
                })

        global_cursor += new_dur

    timings["subtitles"] = new_subs
    timings["total_duration"] = round(global_cursor, 3)
    return timings


def main() -> None:
    cfg = json.loads(SCRIPT_PATH.read_text(encoding="utf-8"))
    slugs = [sc["slug"] for sc in cfg["scenes"]]

    parser = argparse.ArgumentParser(
        description="Replace AI TTS narration segments in promo-video with human studio recordings and rebuild the video.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Expected segment filenames inside --input-dir:\n"
            + "\n".join(f"  - {s}.(wav|mp3|m4a|flac)" for s in slugs)
            + "\n\nExample:\n"
            "  python3 promo-video/replace_voiceover.py --input-dir ./human_audio --dry-run\n"
            "  python3 promo-video/replace_voiceover.py --input-dir ./human_audio\n"
        ),
    )
    parser.add_argument(
        "--input-dir",
        type=pathlib.Path,
        default=None,
        help="Directory containing human-recorded files named 01_intro.wav .. 05_pdf_library_outro.wav (or .mp3/.m4a/.flac).",
    )
    parser.add_argument(
        "--segment",
        action="append",
        default=[],
        metavar="SLUG=PATH",
        help="Replace a specific segment (can be repeated), e.g. --segment 02_sharh_kabir=./v2.wav",
    )
    parser.add_argument(
        "--target-lufs",
        type=float,
        default=float(cfg.get("voice", {}).get("target_lufs", -16.0)),
        help="Target loudness in LUFS (default: -16.0).",
    )
    parser.add_argument(
        "--no-rebuild",
        action="store_true",
        help="Update normalized audio & timings.json/subtitles-ar.vtt only without re-rendering the MP4.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate segment mapping, existing audio files, and pipeline readiness without modifying files.",
    )
    args = parser.parse_args()

    replacements = discover_replacements(slugs, args.input_dir, args.segment)

    print("=== Human Voiceover Replacement Check ===")
    print(f"Configured segments ({len(slugs)}): {', '.join(slugs)}")
    for s in slugs:
        existing = AUDIO_DIR / f"{s}.mp3"
        cur_info = f"{ffprobe_duration(existing):.2f}s" if existing.exists() else "MISSING"
        if s in replacements:
            src = replacements[s]
            new_info = f"{ffprobe_duration(src):.2f}s"
            print(f"  [REPLACE] {s}: {existing.name} ({cur_info}) <- {src} ({new_info})")
        else:
            print(f"  [KEEP]    {s}: {existing.name} ({cur_info})")

    if args.dry_run:
        print("\n[DRY-RUN] Validation complete. No files were modified.")
        return

    if not replacements:
        print("\nNo replacement files provided (use --input-dir or --segment). Nothing changed.")
        return

    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    for slug, src in replacements.items():
        dst = AUDIO_DIR / f"{slug}.mp3"
        print(f"Normalizing {src.name} -> {dst.name} ({args.target_lufs} LUFS)...")
        normalize_human_audio(src, dst, target_lufs=args.target_lufs)

    if TIMINGS_PATH.exists():
        timings = json.loads(TIMINGS_PATH.read_text(encoding="utf-8"))
        timings["voice"] = "human-studio-recording"
        timings = rescale_timings_for_new_durations(timings, cfg)
        TIMINGS_PATH.write_text(json.dumps(timings, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        vtt_lines = ["WEBVTT", ""]
        for i, cue in enumerate(timings["subtitles"], 1):
            vtt_lines.append(str(i))
            vtt_lines.append(f"{fmt_vtt_ts(cue['start'])} --> {fmt_vtt_ts(cue['end'])}")
            vtt_lines.append(cue["text"])
            vtt_lines.append("")
        (AUDIO_DIR / "subtitles-ar.vtt").write_text("\n".join(vtt_lines), encoding="utf-8")
        print(f"✓ Updated timings.json & subtitles-ar.vtt (new total duration: {timings['total_duration']:.2f}s)")

    if not args.no_rebuild:
        print("Rebuilding video & syncing site player via promo-video/build_video.py ...")
        subprocess.run([sys.executable, str(ROOT / "build_video.py")], check=True)
    else:
        print("Skipped MP4 rebuild (--no-rebuild). Run `python3 promo-video/build_video.py` when ready.")


if __name__ == "__main__":
    main()

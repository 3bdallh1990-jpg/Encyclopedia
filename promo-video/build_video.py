#!/usr/bin/env python3
"""Render the 1920x1080@30fps Encyclopedia Introductory Video (zero music, non-musical SFX only)
and synchronize all site player assets (`assets/intro-video/*`, `data/intro-video-ui.js`,
and `promo-video/HUMAN_RECORDING_GUIDE.md`).

Fast single-pass architecture (~80-95s total):
  - Renders all 21 1080p@30fps motion shots in parallel (4 workers) directly at final H.264 quality
    with smooth heritage fade-in/fade-out transitions and matching timescale (30000).
  - Joins all 21 shots via zero-loss stream-copy concat (`-c:v copy`) in ~2 seconds and muxes
    with the -16 LUFS narration + subtle non-musical SFX audio track (`-movflags +faststart`).
"""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
import json
import pathlib
import re
import shutil
import subprocess
import tempfile
import wave

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent
REPO = ROOT.parent
SCRIPT_PATH = ROOT / "voiceover_script.json"
AUDIO_DIR = ROOT / "audio"
TIMINGS_PATH = AUDIO_DIR / "timings.json"
SLIDES_DIR = ROOT / "assets" / "slides"
FN_FRAMES_DIR = ROOT / "assets" / "fn_anim"
SFX_DIR = ROOT / "assets" / "sfx"
OUT_DIR = ROOT / "output"
MASTER_MP4 = OUT_DIR / "encyclopedia-intro-1080p.mp4"

SITE_VIDEO_DIR = REPO / "assets" / "intro-video"
SITE_MP4 = SITE_VIDEO_DIR / "intro-v2.mp4"
SITE_VTT = SITE_VIDEO_DIR / "subtitles-ar.vtt"
INTRO_UI_JS = REPO / "data" / "intro-video-ui.js"

FPS = 30
WIDTH = 1920
HEIGHT = 1080
SR = 48000


def write_wav_mono(path: pathlib.Path, samples: np.ndarray, sr: int = SR) -> None:
    s = np.clip(samples, -1.0, 1.0)
    pcm = (s * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def synthesize_non_musical_sfx() -> dict[str, pathlib.Path]:
    """Synthesize pure acoustic non-musical SFX (zero notes/melodies/chords):
    - soft air whoosh (scene transition)
    - soft archival paper page-turn (shot/PDF transition)
    - gentle neutral cursor tap (interactive footnote click)
    """
    SFX_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(1448)

    n1 = int(0.42 * SR)
    t1 = np.linspace(0, 1, n1, endpoint=False)
    noise1 = rng.standard_normal(n1)
    k1 = np.hanning(95); k1 /= k1.sum()
    smooth1 = np.convolve(noise1, k1, mode="same")
    whoosh = smooth1 * (np.sin(np.pi * t1) ** 1.8) * 0.14
    whoosh_p = SFX_DIR / "sfx_whoosh.wav"
    write_wav_mono(whoosh_p, whoosh)

    n2 = int(0.28 * SR)
    t2 = np.linspace(0, 1, n2, endpoint=False)
    noise2 = rng.standard_normal(n2)
    k2_lo = np.hanning(31); k2_lo /= k2_lo.sum()
    k2_hi = np.hanning(7); k2_hi /= k2_hi.sum()
    band2 = np.convolve(noise2, k2_hi, mode="same") - np.convolve(noise2, k2_lo, mode="same")
    env2 = (t2 ** 0.7) * ((1.0 - t2) ** 2.1) * 5.2
    page_p = SFX_DIR / "sfx_page_turn.wav"
    write_wav_mono(page_p, band2 * env2 * 0.13)

    n3 = int(0.065 * SR)
    t3 = np.linspace(0, 0.065, n3, endpoint=False)
    noise3 = rng.standard_normal(n3)
    k3 = np.hanning(19); k3 /= k3.sum()
    filt3 = np.convolve(noise3, k3, mode="same")
    env3 = np.exp(-t3 / 0.011) * np.minimum(1.0, t3 / 0.002)
    tap_p = SFX_DIR / "sfx_tap.wav"
    write_wav_mono(tap_p, filt3 * env3 * 0.28)

    return {"whoosh": whoosh_p, "page": page_p, "tap": tap_p}


def render_ken_burns_clip(
    img_path: pathlib.Path,
    duration: float,
    out_mp4: pathlib.Path,
    zoom_in: bool = True,
    fade_in: float = 0.26,
    fade_out: float = 0.26,
    fade_color: str = "#FAF4E8",
) -> None:
    """Single-pass 1920x1080@30fps gentle Ken Burns motion clip with warm-ivory fade transitions."""
    frames = max(15, int(round(duration * FPS)))
    exact_dur = frames / FPS
    z_expr = f"1.0+0.024*on/{frames}" if zoom_in else f"1.024-0.024*on/{frames}"
    f_out_start = max(0.05, exact_dur - fade_out)
    vf = (
        f"zoompan=z='{z_expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS},"
        f"fade=t=in:st=0:d={fade_in:.3f}:color={fade_color},"
        f"fade=t=out:st={f_out_start:.3f}:d={fade_out:.3f}:color={fade_color},"
        f"setsar=1,format=yuv420p"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error", "-threads", "2",
            "-i", str(img_path),
            "-vf", vf,
            "-frames:v", str(frames),
            "-r", str(FPS),
            "-video_track_timescale", "30000",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
            "-profile:v", "high", "-level", "4.1",
            "-pix_fmt", "yuv420p",
            str(out_mp4),
        ],
        check=True,
    )


def render_interactive_footnote_clip(duration: float, out_mp4: pathlib.Path) -> list[float]:
    """Render the 6-step animated two-way interactive PDF footnote demo clip in one pass."""
    frames_files = [FN_FRAMES_DIR / f"fn_step_{i}.png" for i in range(6)]
    weights = [0.13, 0.15, 0.21, 0.16, 0.18, 0.17]
    xf = 0.28
    frames = max(30, int(round(duration * FPS)))
    exact_dur = frames / FPS
    raw_durs = [w * (exact_dur + 5 * xf) for w in weights]

    cmd = ["ffmpeg", "-y", "-v", "error", "-threads", "2"]
    for fp, d in zip(frames_files, raw_durs):
        cmd += ["-loop", "1", "-t", f"{d:.3f}", "-i", str(fp)]

    fc_parts = [f"[{i}:v]fps={FPS},scale={WIDTH}:{HEIGHT},format=yuv420p,setsar=1[v{i}]" for i in range(6)]
    cur_label = "v0"
    offset = raw_durs[0] - xf
    click_offsets = []
    for i in range(1, 6):
        next_label = f"xf{i}"
        fc_parts.append(f"[{cur_label}][v{i}]xfade=transition=fade:duration={xf:.3f}:offset={offset:.3f}[{next_label}]")
        if i in (2, 4):
            click_offsets.append(offset)
        offset += raw_durs[i] - xf
        cur_label = next_label

    f_out_start = max(0.1, exact_dur - 0.28)
    fc_parts.append(
        f"[{cur_label}]fade=t=in:st=0:d=0.26:color=#FAF4E8,fade=t=out:st={f_out_start:.3f}:d=0.28:color=#FAF4E8,setsar=1,format=yuv420p[vout]"
    )

    cmd += [
        "-filter_complex", ";".join(fc_parts),
        "-map", "[vout]",
        "-frames:v", str(frames),
        "-r", str(FPS),
        "-video_track_timescale", "30000",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
        "-profile:v", "high", "-level", "4.1",
        "-pix_fmt", "yuv420p",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True)
    return click_offsets


def _render_shot_worker(task: tuple) -> tuple[str, list[float]]:
    kind, img_or_none, duration, out_mp4, zoom_in, fade_color = task
    if kind == "fn_anim":
        clicks = render_interactive_footnote_clip(duration, out_mp4)
        return (out_mp4.name, clicks)
    render_ken_burns_clip(img_or_none, duration, out_mp4, zoom_in=zoom_in, fade_color=fade_color)
    return (out_mp4.name, [])


def build_mixed_audio(timings: dict, sfx: dict[str, pathlib.Path], sfx_events: list[tuple[str, float]], out_wav: pathlib.Path) -> None:
    """Concatenate the 5 normalized narration MP3s and overlay subtle non-musical SFX at exact timestamps."""
    with tempfile.TemporaryDirectory(prefix="promo_amix_") as tmp:
        td = pathlib.Path(tmp)
        concat_txt = td / "narration.txt"
        concat_txt.write_text(
            "\n".join(f"file '{(ROOT / sc['audio_file']).resolve()}'" for sc in timings["scenes"]),
            encoding="utf-8",
        )
        narr_wav = td / "narr_full.wav"
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-f", "concat", "-safe", "0", "-i", str(concat_txt),
                "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le",
                str(narr_wav),
            ],
            check=True,
        )

        with wave.open(str(narr_wav), "rb") as wf:
            narr = np.frombuffer(wf.readframes(wf.getnframes()), dtype="<i2").astype(np.float64) / 32768.0

        sfx_bufs: dict[str, np.ndarray] = {}
        for k, p in sfx.items():
            with wave.open(str(p), "rb") as wf:
                sfx_bufs[k] = np.frombuffer(wf.readframes(wf.getnframes()), dtype="<i2").astype(np.float64) / 32768.0

        gains = {"whoosh": 0.45, "page": 0.42, "tap": 0.55}
        mixed = narr.copy()
        for kind, ts in sfx_events:
            buf = sfx_bufs.get(kind)
            if buf is None:
                continue
            start_idx = max(0, int(round(ts * SR)))
            end_idx = min(len(mixed), start_idx + len(buf))
            if end_idx > start_idx:
                mixed[start_idx:end_idx] += buf[: end_idx - start_idx] * gains.get(kind, 0.4)

        raw_mix = td / "raw_mix.wav"
        write_wav_mono(raw_mix, mixed)

        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-i", str(raw_mix),
                "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
                "-ac", "2", "-ar", str(SR), "-c:a", "pcm_s16le",
                str(out_wav),
            ],
            check=True,
        )


def write_human_recording_guide(cfg: dict, timings: dict) -> None:
    lines = [
        "# دليل التسجيل الصوتي البشري — الفيديو التعريفي لموسوعة الأصول الحنبلية",
        "",
        "أُعدّ هذا الدليل لتمكين استبدال التعليق الصوتي الآلي بتسجيل بشري احترافي **بأمر واحد** دون إعادة برمجة الفيديو أو تعديل المشاهد.",
        "",
        "## مواصفات التسجيل المقترحة",
        "- **صيغة الملف:** `WAV` (48 kHz / 24-bit أو 16-bit، أحادي القناة Mono) أو `MP3` عالي الجودة (`192+ kbps`).",
        "- **الأسلوب:** لغة عربية فصيحة رصينة، هادئة ومتزنة، مع وقفة تنفّس قصيرة (`~0.5 ثانية`) بين الجمل، و**بلا أي موسيقى خلفية**.",
        "- **ضابط هوياتي إلزامي:** نطق اسم القسم الرابع حصراً **«الشرح الكبير على مختصر التحرير»** (يُحظر نطق «الشرح الموحد»).",
        "",
        "## جدول المقاطع الخمسة وأسماء الملفات المطلوبة",
        "",
        "| الرقم | اسم الملف المطلوب | المشهد | المدة المرجعية | النطاق الزمني |",
        "|---:|---|---|---:|---|",
    ]
    for sc in timings["scenes"]:
        s_m, s_s = divmod(sc["global_start"], 60)
        e_m, e_s = divmod(sc["global_end"], 60)
        lines.append(
            f"| {sc['id']} | `{sc['slug']}.wav` | {sc['chapter_full_title']} | `{sc['duration']:.1f} ث` | `{int(s_m):02d}:{s_s:04.1f} – {int(e_m):02d}:{e_s:04.1f}` |"
        )
    tot_m, tot_s = divmod(timings["total_duration"], 60)
    lines += [
        "",
        f"**إجمالي المدة المرجعية:** `{timings['total_duration']:.2f}` ثانية (`{int(tot_m):02d}:{tot_s:05.2f}`).",
        "",
        "## أمر الاستبدال السريع بعد التسجيل",
        "```bash",
        "# فحص تجريبي دون تعديل",
        "python3 promo-video/replace_voiceover.py --input-dir ./my_human_audio --dry-run",
        "",
        "# استبدال وإعادة بناء الفيديو ومزامنة الموقع تلقائياً",
        "python3 promo-video/replace_voiceover.py --input-dir ./my_human_audio",
        "```",
        "",
        "---",
        "",
        "## النص الكامل المشكول لكل مقطع (جاهز للقراءة في الاستوديو)",
        "",
    ]
    for sc in timings["scenes"]:
        lines.append(f"### المقطع {sc['id']}: `{sc['slug']}.wav` — {sc['chapter_label']} (`~{sc['duration']:.1f}` ثانية)")
        lines.append("")
        for sent in sc["sentences"]:
            lines.append(f"- **[{sent['shot']}]** ({sent['duration']:.1f} ث): {sent['text']}")
        lines.append("")

    (ROOT / "HUMAN_RECORDING_GUIDE.md").write_text("\n".join(lines), encoding="utf-8")
    print("✓ Generated promo-video/HUMAN_RECORDING_GUIDE.md", flush=True)


def sync_intro_video_ui_js(timings: dict) -> None:
    """Update TOTAL_DURATION, CHAPTERS, and SUBTITLES inside data/intro-video-ui.js cleanly."""
    js = INTRO_UI_JS.read_text(encoding="utf-8")
    total_dur = round(float(timings["total_duration"]), 3)
    chapters = [
        {
            "id": sc["id"],
            "num": sc["chapter_num"],
            "start": sc["global_start"],
            "end": sc["global_end"],
            "label": sc["chapter_label"],
            "fullTitle": sc["chapter_full_title"],
        }
        for sc in timings["scenes"]
    ]
    subs = [{"start": c["start"], "end": c["end"], "text": c["text"]} for c in timings["subtitles"]]

    js, n1 = re.subn(r"const TOTAL_DURATION = [0-9.]+;", f"const TOTAL_DURATION = {total_dur};", js, count=1)
    assert n1 == 1
    js, n2 = re.subn(r"const CHAPTERS = \[[\s\S]*?\];", f"const CHAPTERS = {json.dumps(chapters, ensure_ascii=False, indent=2)};", js, count=1)
    assert n2 == 1
    js, n3 = re.subn(r"const SUBTITLES = \[[\s\S]*?\];", f"const SUBTITLES = {json.dumps(subs, ensure_ascii=False, indent=2)};", js, count=1)
    assert n3 == 1

    js = js.replace("الشامل (v2.1)", "الشامل (v3.0)")
    js = js.replace(
        "10 فصول سريعة مطابقة لهيكلة الموقع (المقدمة + الأقسام ١ إلى ٨ + الختام)",
        "5 فصول متكاملة (المقدمة • الشرح الكبير و٧ مجلدات PDF • الشروح والتطور • المصطلحات الأصولية • المكتبة والبحث والخاتمة)",
    )
    INTRO_UI_JS.write_text(js, encoding="utf-8")
    print(f"✓ Synced data/intro-video-ui.js (TOTAL_DURATION={total_dur}s, {len(chapters)} chapters, {len(subs)} subtitles)", flush=True)


def main() -> None:
    cfg = json.loads(SCRIPT_PATH.read_text(encoding="utf-8"))
    timings = json.loads(TIMINGS_PATH.read_text(encoding="utf-8"))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    SITE_VIDEO_DIR.mkdir(parents=True, exist_ok=True)

    sfx = synthesize_non_musical_sfx()
    print("✓ Synthesized non-musical acoustic SFX (whoosh, page-turn, gentle click)", flush=True)

    sfx_events: list[tuple[str, float]] = []

    with tempfile.TemporaryDirectory(prefix="promo_vid_") as tmp:
        td = pathlib.Path(tmp)
        shot_tasks = []
        ordered_clips: list[pathlib.Path] = []

        for s_idx, sc in enumerate(timings["scenes"]):
            sc_dur = float(sc["duration"])
            sc_start = float(sc["global_start"])
            sents = sc["sentences"]
            n_shots = len(sents)

            for i, sent in enumerate(sents):
                w_start = 0.0 if i == 0 else (sents[i - 1]["local_end"] + sent["local_start"]) / 2.0
                w_end = sc_dur if i == n_shots - 1 else (sent["local_end"] + sents[i + 1]["local_start"]) / 2.0
                clip_dur = max(1.2, w_end - w_start)

                shot_name = sent["shot"]
                clip_out = td / f"{sc['slug']}_shot_{i:02d}_{shot_name}.mp4"
                fade_color = "#0C2520" if shot_name in ("s1_01_title", "s5_03_outro") else "#FAF4E8"

                if shot_name == "s2_06_pdf_interactive_fn":
                    shot_tasks.append(("fn_anim", None, clip_dur, clip_out, True, fade_color, sc_start + w_start))
                else:
                    slide_p = SLIDES_DIR / f"{shot_name}.png"
                    if not slide_p.exists():
                        raise FileNotFoundError(f"Missing captured slide: {slide_p}")
                    shot_tasks.append(("slide", slide_p, clip_dur, clip_out, ((i + s_idx) % 2 == 0), fade_color, sc_start + w_start))

                ordered_clips.append(clip_out)
                if i > 0:
                    sfx_events.append(("page", sc_start + w_start - 0.06))

            if s_idx > 0:
                sfx_events.append(("whoosh", sc_start - 0.14))

        print(f"Rendering {len(shot_tasks)} single-pass 1080p@30fps clips in parallel (4 workers)...", flush=True)
        worker_args = [(t[0], t[1], t[2], t[3], t[4], t[5]) for t in shot_tasks]
        with ProcessPoolExecutor(max_workers=4) as ex:
            results = list(ex.map(_render_shot_worker, worker_args))
        for (name, clicks), task_meta in zip(results, shot_tasks):
            for c_off in clicks:
                sfx_events.append(("tap", task_meta[6] + c_off))
            print(f"  ✓ {name}", flush=True)

        # Build final mixed audio track (-16 LUFS, 48kHz stereo)
        mixed_wav = td / "mixed_audio.wav"
        build_mixed_audio(timings, sfx, sfx_events, mixed_wav)
        print("✓ Mixed normalized narration + non-musical SFX (-16 LUFS)", flush=True)

        # Zero-reencode stream-copy concat + AAC mux in ~2 seconds!
        concat_list = td / "video_concat.txt"
        concat_list.write_text("\n".join(f"file '{p}'" for p in ordered_clips), encoding="utf-8")

        total_dur = float(timings["total_duration"])
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-f", "concat", "-safe", "0", "-i", str(concat_list),
                "-i", str(mixed_wav),
                "-map", "0:v:0", "-map", "1:a:0",
                "-t", f"{total_dur:.3f}",
                "-c:v", "copy",
                "-c:a", "aac", "-b:a", "160k", "-ar", str(SR), "-ac", "2",
                "-movflags", "+faststart",
                "-metadata", f"title={cfg['title']}",
                "-metadata", f"artist={cfg['author']}",
                "-metadata", "comment=موسوعة الأصول الحنبلية — الشرح الكبير على مختصر التحرير (بلا موسيقى)",
                str(MASTER_MP4),
            ],
            check=True,
        )

    size_mb = MASTER_MP4.stat().st_size / (1024 * 1024)
    print(f"\n✓ Exported master video: {MASTER_MP4} ({size_mb:.2f} MB)", flush=True)

    shutil.copy2(MASTER_MP4, SITE_MP4)
    shutil.copy2(AUDIO_DIR / "subtitles-ar.vtt", SITE_VTT)
    sync_intro_video_ui_js(timings)
    write_human_recording_guide(cfg, timings)
    print(f"✓ Synced site video: {SITE_MP4} & {SITE_VTT}", flush=True)


if __name__ == "__main__":
    main()

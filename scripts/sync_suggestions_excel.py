#!/usr/bin/env python3
"""
مزامنة اقتراحات وملاحظات زوار «موسوعة الأصول الحنبلية» وتوليد ملف Excel منظّم (.xlsx)
وتقرير المراجعة الأسبوعي (مساء كل سبت).

مصادر البيانات المدعومة (تُدمج تلقائياً دون تكرار):
1. رابط تصدير Google Apps Script عبر المتغيرين:
   - SUGGESTIONS_EXPORT_URL
   - SUGGESTIONS_SYNC_TOKEN
2. قضايا GitHub Issues الموسومة بـ `اقتراح-زائر` عبر المتغيرين:
   - GITHUB_TOKEN
   - GITHUB_REPOSITORY
3. الأرشيف المحلي السابق: suggestions/suggestions_data.json
"""

from __future__ import annotations

import csv
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

KUWAIT_TZ = timezone(timedelta(hours=3))
ROOT_DIR = Path(__file__).resolve().parent.parent
SUGGESTIONS_DIR = ROOT_DIR / "suggestions"
DATA_JSON_PATH = SUGGESTIONS_DIR / "suggestions_data.json"
EXCEL_PATH = SUGGESTIONS_DIR / "اقتراحات_وملاحظات_الزوار.xlsx"
REPORT_MD_PATH = SUGGESTIONS_DIR / "weekly_report_latest.md"

HEADERS = [
    "الرقم المرجعي",
    "التاريخ والوقت",
    "الأسبوع",
    "نوع الملاحظة",
    "القسم",
    "المسألة / المصطلح",
    "نص الاقتراح أو الملاحظة",
    "المرجع المؤيد",
    "اسم الزائر",
    "حالة التواصل",
    "حالة المراجعة",
    "قرار المراجعة / ملاحظة المعدّ",
]

STATUS_OPTIONS = [
    "جديد",
    "معتمد للتنفيذ",
    "تم التنفيذ",
    "مؤجل",
    "غير مناسب",
]

STATUS_COLORS = {
    "جديد": ("FEF3C7", "92400E"),
    "معتمد للتنفيذ": ("DBEAFE", "1E40AF"),
    "تم التنفيذ": ("D1FAE5", "065F46"),
    "مؤجل": ("F1F5F9", "334155"),
    "غير مناسب": ("FEE2E2", "991B1B"),
}


def now_kuwait() -> datetime:
    return datetime.now(KUWAIT_TZ)


def iso_week_str(dt: datetime) -> str:
    iso = dt.isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


def parse_dt(val: str) -> datetime | None:
    s = str(val or "").strip()
    if not s:
        return None
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).replace(tzinfo=KUWAIT_TZ)
        except ValueError:
            pass
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            return dt.replace(tzinfo=KUWAIT_TZ)
        return dt.astimezone(KUWAIT_TZ)
    except ValueError:
        return None


def safe_excel_text(val: Any) -> str:
    text = str(val or "").replace("\r\n", "\n").strip()
    if text and text[0] in ("=", "+", "-", "@"):
        return "'" + text
    return text


def redact_contact(val: Any) -> str:
    text = str(val or "").strip()
    if not text:
        return ""
    return "محفوظ بخصوصية لدى المعدّ"


def normalize_record(rec: dict[str, Any]) -> dict[str, str]:
    dt = parse_dt(str(rec.get("createdAt") or ""))
    created_str = dt.strftime("%Y-%m-%d %H:%M") if dt else str(rec.get("createdAt") or "").strip()
    week = str(rec.get("week") or "").strip() or (iso_week_str(dt) if dt else "")
    status = str(rec.get("status") or "جديد").strip() or "جديد"
    return {
        "refId": str(rec.get("refId") or "").strip(),
        "createdAt": created_str,
        "week": week,
        "type": str(rec.get("type") or "ملاحظة عامة").strip(),
        "section": str(rec.get("section") or "الموسوعة عموماً").strip(),
        "target": str(rec.get("target") or "").strip(),
        "message": str(rec.get("message") or "").strip(),
        "reference": str(rec.get("reference") or "").strip(),
        "name": str(rec.get("name") or "زائر").strip() or "زائر",
        "contact": redact_contact(rec.get("contact")),
        "status": status,
        "reviewNote": str(rec.get("reviewNote") or "").strip(),
    }


def load_local_json() -> list[dict[str, str]]:
    if not DATA_JSON_PATH.exists():
        return []
    try:
        data = json.loads(DATA_JSON_PATH.read_text(encoding="utf-8"))
        items = data.get("items", []) if isinstance(data, dict) else data
        if not isinstance(items, list):
            return []
        return [normalize_record(it) for it in items if isinstance(it, dict) and it.get("refId")]
    except Exception as exc:
        print(f"[تحذير] تعذّرت قراءة الأرشيف المحلي: {exc}", file=sys.stderr)
        return []


def load_formspree_csv_items() -> list[dict[str, str]]:
    """استيراد أي ملف CSV مُصدَّر من Formspree أو من المتصفح وموضوع داخل مجلد suggestions/."""
    if not SUGGESTIONS_DIR.exists():
        return []
    imported: list[dict[str, str]] = []
    for csv_path in sorted(SUGGESTIONS_DIR.glob("*.csv")):
        try:
            with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
                reader = csv.DictReader(fh)
                for idx, row in enumerate(reader, start=1):
                    msg = (row.get("message") or row.get("نص الاقتراح أو الملاحظة") or "").strip()
                    if not msg:
                        continue
                    ref_id = (
                        row.get("ref_id")
                        or row.get("refId")
                        or row.get("الرقم المرجعي")
                        or f"FS-{csv_path.stem}-{idx:03d}"
                    ).strip()
                    created = (
                        row.get("_date")
                        or row.get("date")
                        or row.get("created_at")
                        or row.get("التاريخ والوقت")
                        or ""
                    ).strip()
                    imported.append(
                        normalize_record(
                            {
                                "refId": ref_id,
                                "createdAt": created,
                                "type": row.get("type") or row.get("نوع الملاحظة") or "ملاحظة عامة",
                                "section": row.get("section") or row.get("القسم") or "الموسوعة عموماً",
                                "target": row.get("target") or row.get("المسألة / المصطلح") or "",
                                "message": msg,
                                "reference": row.get("reference") or row.get("المرجع المؤيد") or "",
                                "name": row.get("visitor_name") or row.get("name") or row.get("اسم الزائر") or "زائر",
                                "contact": row.get("contact") or row.get("وسيلة التواصل") or "",
                                "status": row.get("status") or row.get("حالة المراجعة") or "جديد",
                                "reviewNote": row.get("reviewNote") or "",
                            }
                        )
                    )
        except Exception as exc:
            print(f"[تحذير] تعذّر استيراد ملف CSV ({csv_path.name}): {exc}", file=sys.stderr)
    if imported:
        print(f"[نجاح] تم استيراد {len(imported)} ملاحظة من ملفات CSV.")
    return imported


def fetch_google_apps_script_items() -> list[dict[str, str]]:
    export_url = os.environ.get("SUGGESTIONS_EXPORT_URL", "").strip()
    sync_token = os.environ.get("SUGGESTIONS_SYNC_TOKEN", "").strip()
    if not export_url or not sync_token:
        print("[معلومة] لم يُضبط SUGGESTIONS_EXPORT_URL أو SUGGESTIONS_SYNC_TOKEN؛ سيتم تخطي جلب Google Sheets.")
        return []

    sep = "&" if "?" in export_url else "?"
    url = f"{export_url}{sep}action=export&token={urllib.parse.quote(sync_token)}"
    req = urllib.request.Request(url, headers={"User-Agent": "Hanbali-Usul-Encyclopedia-Sync/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"[تحذير] تعذّر جلب البيانات من Google Apps Script: {exc}", file=sys.stderr)
        return []

    if not payload.get("ok"):
        print(f"[تحذير] استجابة غير ناجحة من Google Apps Script: {payload.get('error')}", file=sys.stderr)
        return []

    items = payload.get("items", [])
    print(f"[نجاح] تم جلب {len(items)} ملاحظة من Google Sheets.")
    return [normalize_record(it) for it in items if isinstance(it, dict) and it.get("refId")]


def parse_github_issue_body(body: str) -> dict[str, str]:
    extracted: dict[str, str] = {}
    field_map = {
        "الرقم المرجعي": "refId",
        "نوع الملاحظة": "type",
        "القسم": "section",
        "المسألة / المصطلح": "target",
        "المصدر أو العزو المؤيد": "reference",
        "اسم الزائر": "name",
    }
    for ar_label, key in field_map.items():
        m = re.search(rf"\*\*{re.escape(ar_label)}:\*\*\s*(.+)", body)
        if m:
            extracted[key] = m.group(1).strip()

    msg_match = re.search(r"###\s*نص الاقتراح أو الملاحظة\s*\n+([\s\S]+)$", body)
    if msg_match:
        extracted["message"] = msg_match.group(1).strip()
    else:
        extracted["message"] = body.strip()
    return extracted


def fetch_github_issues_items() -> list[dict[str, str]]:
    repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if not repo:
        return []

    label_q = urllib.parse.quote("اقتراح-زائر")
    url = f"https://api.github.com/repos/{repo}/issues?labels={label_q}&state=all&per_page=100"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "Hanbali-Usul-Encyclopedia-Sync/1.0",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            issues = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        print(f"[معلومة] لم تُجلب قضايا GitHub ({exc}).")
        return []

    results: list[dict[str, str]] = []
    for issue in issues:
        if "pull_request" in issue:
            continue
        parsed = parse_github_issue_body(str(issue.get("body") or ""))
        created_dt = parse_dt(str(issue.get("created_at") or ""))
        status = "تم التنفيذ" if issue.get("state") == "closed" else "جديد"
        rec = normalize_record(
            {
                "refId": parsed.get("refId") or f"GH-{issue['number']}",
                "createdAt": created_dt.strftime("%Y-%m-%d %H:%M") if created_dt else "",
                "type": parsed.get("type") or "ملاحظة عبر GitHub",
                "section": parsed.get("section") or "الموسوعة عموماً",
                "target": parsed.get("target") or str(issue.get("title") or ""),
                "message": parsed.get("message") or str(issue.get("title") or ""),
                "reference": parsed.get("reference") or "",
                "name": parsed.get("name") or (issue.get("user") or {}).get("login") or "زائر",
                "contact": "",
                "status": status,
                "reviewNote": f"GitHub Issue #{issue['number']}",
            }
        )
        results.append(rec)

    if results:
        print(f"[نجاح] تم جلب {len(results)} ملاحظة من GitHub Issues.")
    return results


def merge_records(
    local_items: list[dict[str, str]],
    gas_items: list[dict[str, str]],
    gh_items: list[dict[str, str]],
) -> list[dict[str, str]]:
    merged: dict[str, dict[str, str]] = {}
    for item in local_items:
        merged[item["refId"]] = item
    for item in gh_items:
        if item["refId"] not in merged:
            merged[item["refId"]] = item
    # سجلات Google Sheets لها الأولوية لأنها الأحدث من حيث حالة المراجعة والملاحظات
    for item in gas_items:
        merged[item["refId"]] = item

    def sort_key(r: dict[str, str]) -> str:
        return r.get("createdAt") or ""

    return sorted(merged.values(), key=sort_key, reverse=True)


def style_table_sheet(ws, rows: list[dict[str, str]]) -> None:
    ws.views.sheetView[0].rightToLeft = True
    ws.freeze_panes = "A2"

    header_fill = PatternFill(start_color="0F766E", end_color="0F766E", fill_type="solid")
    header_font = Font(name="Arial", size=11, bold=True, color="FFFFFF")
    cell_font = Font(name="Arial", size=10, color="0F172A")
    alt_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
    thin = Side(border_style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    ws.append(HEADERS)
    ws.row_dimensions[1].height = 32
    for col_idx in range(1, len(HEADERS) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="right", vertical="center", wrap_text=True)
        cell.border = border

    for idx, rec in enumerate(rows, start=2):
        row_values = [
            safe_excel_text(rec["refId"]),
            safe_excel_text(rec["createdAt"]),
            safe_excel_text(rec["week"]),
            safe_excel_text(rec["type"]),
            safe_excel_text(rec["section"]),
            safe_excel_text(rec["target"]),
            safe_excel_text(rec["message"]),
            safe_excel_text(rec["reference"]),
            safe_excel_text(rec["name"]),
            safe_excel_text(rec["contact"]),
            safe_excel_text(rec["status"]),
            safe_excel_text(rec["reviewNote"]),
        ]
        ws.append(row_values)
        is_alt = idx % 2 == 0
        for col_idx in range(1, len(HEADERS) + 1):
            cell = ws.cell(row=idx, column=col_idx)
            cell.font = cell_font
            cell.alignment = Alignment(horizontal="right", vertical="top", wrap_text=True)
            cell.border = border
            if is_alt:
                cell.fill = alt_fill

        # تلوين خلية حالة المراجعة
        status_cell = ws.cell(row=idx, column=11)
        bg_hex, fg_hex = STATUS_COLORS.get(rec["status"], ("F1F5F9", "0F172A"))
        status_cell.fill = PatternFill(start_color=bg_hex, end_color=bg_hex, fill_type="solid")
        status_cell.font = Font(name="Arial", size=10, bold=True, color=fg_hex)
        status_cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

        # ضبط ارتفاع الصف حسب طول النص
        msg_lines = max(2, len(rec["message"]) // 55 + rec["message"].count("\n") + 1)
        ws.row_dimensions[idx].height = min(140, max(26, msg_lines * 18))

    widths = [18, 18, 12, 22, 24, 30, 56, 28, 18, 24, 16, 30]
    for col_idx, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    last_row = max(2, len(rows) + 1)
    ws.auto_filter.ref = f"A1:{get_column_letter(len(HEADERS))}{last_row}"

    # قائمة منسدلة لحالة المراجعة
    dv = DataValidation(type="list", formula1=f'"{",".join(STATUS_OPTIONS)}"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"K2:K{max(500, last_row + 100)}")


def build_summary_sheet(ws, all_items: list[dict[str, str]], weekly_items: list[dict[str, str]], pending_items: list[dict[str, str]], generated_at: datetime) -> None:
    ws.views.sheetView[0].rightToLeft = True

    title_fill = PatternFill(start_color="0F766E", end_color="0F766E", fill_type="solid")
    sub_fill = PatternFill(start_color="F0FDFA", end_color="F0FDFA", fill_type="solid")
    sec_fill = PatternFill(start_color="E2E8F0", end_color="E2E8F0", fill_type="solid")
    thin = Side(border_style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    ws.merge_cells("A1:D1")
    ws["A1"] = "ملخص المراجعة الأسبوعية لاقتراحات وملاحظات زوار «موسوعة الأصول الحنبلية»"
    ws["A1"].fill = title_fill
    ws["A1"].font = Font(name="Arial", size=14, bold=True, color="FFFFFF")
    ws["A1"].alignment = Alignment(horizontal="right", vertical="center")
    ws.row_dimensions[1].height = 38

    ws.merge_cells("A2:D2")
    ws["A2"] = f"آخر تحديث: {generated_at.strftime('%Y-%m-%d %H:%M')} (بتوقيت الكويت) • موعد المراجعة: مساء كل يوم سبت"
    ws["A2"].fill = sub_fill
    ws["A2"].font = Font(name="Arial", size=10, italic=True, color="0F766E")
    ws["A2"].alignment = Alignment(horizontal="right", vertical="center")
    ws.row_dimensions[2].height = 24

    # مؤشرات رئيسية
    kpis = [
        ("إجمالي الاقتراحات في السجل الكامل", len(all_items)),
        ("اقتراحات الأسبوع الأخير (آخر 7 أيام)", len(weekly_items)),
        ("ملاحظات بانتظار المراجعة (حالة: جديد)", len(pending_items)),
        ("ملاحظات تم تنفيذها وإضافتها للموسوعة", sum(1 for r in all_items if r["status"] == "تم التنفيذ")),
    ]

    ws["A4"] = "المؤشر"
    ws["B4"] = "العدد"
    for c in ("A4", "B4"):
        ws[c].fill = sec_fill
        ws[c].font = Font(name="Arial", size=11, bold=True, color="0F172A")
        ws[c].alignment = Alignment(horizontal="right", vertical="center")
        ws[c].border = border
    ws.row_dimensions[4].height = 26

    for idx, (label, val) in enumerate(kpis, start=5):
        ws.cell(row=idx, column=1, value=label)
        ws.cell(row=idx, column=2, value=val)
        for col_i in (1, 2):
            cell = ws.cell(row=idx, column=col_i)
            cell.font = Font(name="Arial", size=10, bold=(col_i == 2), color="0F172A")
            cell.alignment = Alignment(horizontal="right" if col_i == 1 else "center", vertical="center")
            cell.border = border
        ws.row_dimensions[idx].height = 24

    # التوزيع حسب النوع
    type_counts = Counter(r["type"] for r in all_items)
    row_start = 10
    ws.cell(row=row_start, column=1, value="التوزيع حسب نوع الملاحظة")
    ws.cell(row=row_start, column=2, value="العدد")
    for col_i in (1, 2):
        cell = ws.cell(row=row_start, column=col_i)
        cell.fill = sec_fill
        cell.font = Font(name="Arial", size=11, bold=True, color="0F172A")
        cell.alignment = Alignment(horizontal="right", vertical="center")
        cell.border = border
    ws.row_dimensions[row_start].height = 26

    default_types = [
        "تصحيح علمي أو منهجي",
        "تصحيح مطبعي أو تشكيل",
        "إضافة فائدة أو مصدر وعزو",
        "اقتراح تطويري للموقع",
        "ملاحظة عامة",
    ]
    all_types = list(dict.fromkeys(default_types + list(type_counts.keys())))
    for offset, t_label in enumerate(all_types, start=1):
        r_idx = row_start + offset
        ws.cell(row=r_idx, column=1, value=t_label)
        ws.cell(row=r_idx, column=2, value=type_counts.get(t_label, 0))
        for col_i in (1, 2):
            cell = ws.cell(row=r_idx, column=col_i)
            cell.font = Font(name="Arial", size=10, color="0F172A")
            cell.alignment = Alignment(horizontal="right" if col_i == 1 else "center", vertical="center")
            cell.border = border
        ws.row_dimensions[r_idx].height = 22

    # التوزيع حسب حالة المراجعة
    status_counts = Counter(r["status"] for r in all_items)
    ws.cell(row=4, column=3, value="التوزيع حسب حالة المراجعة")
    ws.cell(row=4, column=4, value="العدد")
    for col_i in (3, 4):
        cell = ws.cell(row=4, column=col_i)
        cell.fill = sec_fill
        cell.font = Font(name="Arial", size=11, bold=True, color="0F172A")
        cell.alignment = Alignment(horizontal="right", vertical="center")
        cell.border = border

    for offset, st in enumerate(STATUS_OPTIONS, start=1):
        r_idx = 4 + offset
        ws.cell(row=r_idx, column=3, value=st)
        ws.cell(row=r_idx, column=4, value=status_counts.get(st, 0))
        bg_hex, fg_hex = STATUS_COLORS.get(st, ("F8FAFC", "0F172A"))
        c3 = ws.cell(row=r_idx, column=3)
        c3.fill = PatternFill(start_color=bg_hex, end_color=bg_hex, fill_type="solid")
        c3.font = Font(name="Arial", size=10, bold=True, color=fg_hex)
        c3.alignment = Alignment(horizontal="right", vertical="center")
        c3.border = border

        c4 = ws.cell(row=r_idx, column=4)
        c4.font = Font(name="Arial", size=10, bold=True, color="0F172A")
        c4.alignment = Alignment(horizontal="center", vertical="center")
        c4.border = border

    ws.column_dimensions["A"].width = 40
    ws.column_dimensions["B"].width = 16
    ws.column_dimensions["C"].width = 30
    ws.column_dimensions["D"].width = 16


def write_excel(all_items: list[dict[str, str]], weekly_items: list[dict[str, str]], pending_items: list[dict[str, str]], generated_at: datetime) -> None:
    wb = Workbook()
    ws_summary = wb.active
    ws_summary.title = "ملخص المراجعة الأسبوعية"
    build_summary_sheet(ws_summary, all_items, weekly_items, pending_items, generated_at)

    # اقتراحات الأسبوع + كل ما لا يزال "جديد" (مرتّب بدون تكرار)
    review_queue_map: dict[str, dict[str, str]] = {}
    for item in weekly_items + pending_items:
        review_queue_map[item["refId"]] = item
    review_queue = sorted(review_queue_map.values(), key=lambda r: r.get("createdAt") or "", reverse=True)

    ws_week = wb.create_sheet("اقتراحات هذا الأسبوع")
    style_table_sheet(ws_week, review_queue)

    ws_all = wb.create_sheet("السجل الكامل للاقتراحات")
    style_table_sheet(ws_all, all_items)

    SUGGESTIONS_DIR.mkdir(parents=True, exist_ok=True)
    wb.save(EXCEL_PATH)
    print(f"[نجاح] تم توليد ملف Excel: {EXCEL_PATH}")


def write_markdown_report(all_items: list[dict[str, str]], weekly_items: list[dict[str, str]], pending_items: list[dict[str, str]], generated_at: datetime) -> None:
    today_str = generated_at.strftime("%Y-%m-%d")
    time_str = generated_at.strftime("%Y-%m-%d %H:%M")

    review_map: dict[str, dict[str, str]] = {}
    for item in weekly_items + pending_items:
        review_map[item["refId"]] = item
    review_list = sorted(review_map.values(), key=lambda r: r.get("createdAt") or "", reverse=True)

    lines = [
        f"# تقرير المراجعة الأسبوعية لاقتراحات زوار «موسوعة الأصول الحنبلية» ({today_str})",
        "",
        f"- **تاريخ التوليد:** {time_str} (بتوقيت الكويت)",
        f"- **ملاحظات الأسبوع الأخير (آخر 7 أيام):** {len(weekly_items)}",
        f"- **ملاحظات بانتظار المراجعة (`جديد`):** {len(pending_items)}",
        f"- **إجمالي السجل الكامل:** {len(all_items)}",
        "- **ملف Excel المحدّث:** `suggestions/اقتراحات_وملاحظات_الزوار.xlsx`",
        "",
    ]

    if not review_list:
        lines.append("> لا توجد ملاحظات جديدة أو قيد المراجعة خلال هذا الأسبوع حتى الآن.")
    else:
        lines.extend(
            [
                "## قائمة الاقتراحات والملاحظات المعروضة للمراجعة",
                "",
                "| الرقم المرجعي | التاريخ | النوع | الموضع / المسألة | نص الاقتراح أو الملاحظة | المرجع المؤيد | المُرسِل | الحالة |",
                "|---|---|---|---|---|---|---|---|",
            ]
        )
        for it in review_list:
            def esc_md(s: str) -> str:
                return str(s or "—").replace("|", "\\|").replace("\n", "<br>")

            loc = it["target"] if it["target"] else it["section"]
            lines.append(
                f"| `{esc_md(it['refId'])}` | {esc_md(it['createdAt'])} | {esc_md(it['type'])} | {esc_md(loc)} | {esc_md(it['message'])} | {esc_md(it['reference'] or '—')} | {esc_md(it['name'])} | **{esc_md(it['status'])}** |"
            )

    lines.extend(
        [
            "",
            "---",
            "*لتنفيذ الملاحظات المناسبة: حدّد أرقام الملاحظات المعتمدة هنا أو في ملف Excel، وسنطبّق التعديلات والتصحيحات مباشرة على الموقع وملفَي Word وPDF.*",
            "",
        ]
    )

    REPORT_MD_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"[نجاح] تم توليد التقرير الأسبوعي: {REPORT_MD_PATH}")


def main() -> int:
    generated_at = now_kuwait()
    seven_days_ago = generated_at - timedelta(days=7)

    local_items = load_local_json()
    csv_items = load_formspree_csv_items()
    gas_items = fetch_google_apps_script_items()
    gh_items = fetch_github_issues_items()

    all_items = merge_records(local_items + csv_items, gas_items, gh_items)

    weekly_items = [
        r for r in all_items
        if (dt := parse_dt(r.get("createdAt", ""))) is not None and dt >= seven_days_ago
    ]
    pending_items = [r for r in all_items if r.get("status") in ("", "جديد")]

    SUGGESTIONS_DIR.mkdir(parents=True, exist_ok=True)
    DATA_JSON_PATH.write_text(
        json.dumps(
            {
                "updatedAt": generated_at.strftime("%Y-%m-%d %H:%M"),
                "timezone": "Asia/Kuwait",
                "totalCount": len(all_items),
                "weeklyCount": len(weekly_items),
                "pendingCount": len(pending_items),
                "items": all_items,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    write_excel(all_items, weekly_items, pending_items, generated_at)
    write_markdown_report(all_items, weekly_items, pending_items, generated_at)

    # إخراج متغيرات GitHub Actions عند التشغيل داخل Workflow
    gh_output = os.environ.get("GITHUB_OUTPUT")
    if gh_output:
        with open(gh_output, "a", encoding="utf-8") as fh:
            fh.write(f"total_count={len(all_items)}\n")
            fh.write(f"weekly_count={len(weekly_items)}\n")
            fh.write(f"pending_count={len(pending_items)}\n")
            fh.write(f"report_date={generated_at.strftime('%Y-%m-%d')}\n")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

/**
 * موسوعة الأصول الحنبلية — سكربت استقبال اقتراحات وملاحظات الزوار والتقرير الأسبوعي (مساء السبت)
 *
 * المهام:
 * 1. استقبال الاقتراحات والملاحظات مباشرة من موقع الموسوعة بدون تسجيل دخول للزائر (doPost).
 * 2. حفظها في جدول Google Sheets منسّق بالعربية (RTL) مع رقم مرجعي وحالة مراجعة.
 * 3. إرسال تقرير أسبوعي كل مساء سبت (الساعة 8 مساءً بتوقيت الكويت) إلى بريدك مرفقاً بملف Excel (.xlsx).
 * 4. توفير نقطة تصدير محمية برمز سري (doGet?action=export&token=...) لمزامنة ملف Excel في مستودع GitHub.
 */

const CONFIG = {
  SHEET_NAME: 'الاقتراحات والملاحظات',
  TIMEZONE: 'Asia/Kuwait',
  // اتركه فارغاً ليُرسل التقرير إلى بريدك صاحب الجدول تلقائياً، أو اكتب بريدك المفضّل هنا:
  OWNER_EMAIL: '3bdallh1990@gmail.com',
  // رمز سري للمزامنة مع GitHub Actions (يُنشأ تلقائياً عند تشغيل setupEncyclopediaFeedback إن تركته فارغاً)
  SYNC_TOKEN: '',
  // هل يُرسل بريد في الأسابيع التي لا توجد فيها أي ملاحظات جديدة ولا ملاحظات غير مراجعة؟
  SEND_EMAIL_WHEN_COMPLETELY_EMPTY: false,
  ENCYCLOPEDIA_URL: 'https://3bdallh1990-jpg.github.io/Encyclopedia/'
};

const HEADERS = [
  'الرقم المرجعي',
  'التاريخ والوقت',
  'الأسبوع',
  'نوع الملاحظة',
  'القسم',
  'المسألة / المصطلح',
  'نص الاقتراح أو الملاحظة',
  'المرجع المؤيد',
  'اسم الزائر',
  'وسيلة التواصل',
  'حالة المراجعة',
  'قرار المراجعة / ملاحظة المعدّ'
];

const STATUS_OPTIONS = [
  'جديد',
  'معتمد للتنفيذ',
  'تم التنفيذ',
  'مؤجل',
  'غير مناسب'
];

/**
 * شغّل هذه الدالة مرة واحدة فقط بعد لصق الكود:
 * - تُنشئ الورقة وتنسّقها بالعربية (من اليمين لليسار)
 * - تُنشئ رمز المزامنة السري SYNC_TOKEN
 * - تُجدول إرسال التقرير الأسبوعي + ملف Excel كل يوم سبت الساعة 8 مساءً بتوقيت الكويت
 */
function setupEncyclopediaFeedback() {
  const sheet = ensureSheet_();
  const token = getOrCreateSyncToken_();

  // إزالة أي مشغّل سابق لنفس الدالة لمنع التكرار
  const triggers = ScriptApp.getProjectTriggers();
  triggers.forEach(t => {
    if (t.getHandlerFunction() === 'sendWeeklySaturdayReport') {
      ScriptApp.deleteTrigger(t);
    }
  });

  // جدولة التقرير الأسبوعي: كل سبت بين 8:00 و 9:00 مساءً بتوقيت الملف (الكويت)
  SpreadsheetApp.getActiveSpreadsheet().setSpreadsheetTimeZone(CONFIG.TIMEZONE);
  ScriptApp.newTrigger('sendWeeklySaturdayReport')
    .timeBased()
    .onWeekDay(ScriptApp.WeekDay.SATURDAY)
    .atHour(20)
    .create();

  Logger.log('✅ تم إعداد جدول «' + sheet.getName() + '» وجدولة التقرير الأسبوعي لمساء كل سبت بنجاح.');
  Logger.log('🔐 رمز المزامنة السري (SUGGESTIONS_SYNC_TOKEN) لإضافته في GitHub Secrets إن رغبت: ' + token);
}

/**
 * استقبال اقتراح جديد من نموذج الموقع (بدون الحاجة لتسجيل دخول الزائر)
 */
function doPost(e) {
  const lock = LockService.getScriptLock();
  try {
    lock.waitLock(15000);

    const rawBody = e && e.postData && e.postData.contents ? e.postData.contents : '{}';
    const data = JSON.parse(rawBody);

    // حقل الحماية من البريد المزعج (Honeypot)
    if (data.website && String(data.website).trim() !== '') {
      return jsonResponse_({ ok: true, id: 'OK' });
    }

    const message = sanitizeText_(data.message, 3000);
    if (!message || message.length < 5) {
      return jsonResponse_({ ok: false, error: 'نص الملاحظة قصير جداً أو فارغ.' });
    }

    const sheet = ensureSheet_();
    const now = new Date();
    const dateStr = Utilities.formatDate(now, CONFIG.TIMEZONE, 'yyyy-MM-dd HH:mm');
    const weekStr = Utilities.formatDate(now, CONFIG.TIMEZONE, "YYYY-'W'ww");
    const seq = String(Math.max(1, sheet.getLastRow())).padStart(3, '0');
    const refId = 'SUG-' + Utilities.formatDate(now, CONFIG.TIMEZONE, 'yyyyMMdd') + '-' + seq;

    const row = [
      refId,
      dateStr,
      weekStr,
      sanitizeCell_(data.type || 'ملاحظة عامة', 120),
      sanitizeCell_(data.section || 'الموسوعة عموماً', 180),
      sanitizeCell_(data.target || '', 260),
      sanitizeCell_(message, 3000),
      sanitizeCell_(data.reference || '', 400),
      sanitizeCell_(data.name || 'زائر', 120),
      sanitizeCell_(data.contact || '', 160),
      'جديد',
      ''
    ];

    sheet.appendRow(row);
    const newRowIdx = sheet.getLastRow();
    styleDataRow_(sheet, newRowIdx);

    return jsonResponse_({
      ok: true,
      id: refId,
      timestamp: dateStr
    });
  } catch (err) {
    return jsonResponse_({
      ok: false,
      error: 'حدث خطأ أثناء حفظ الملاحظة: ' + err.message
    });
  } finally {
    try { lock.releaseLock(); } catch (_) {}
  }
}

/**
 * فحص الاتصال (?action=ping) أو تصدير البيانات بصيغة JSON لمزامنة GitHub Actions (?action=export&token=...)
 */
function doGet(e) {
  const params = (e && e.parameter) || {};
  const action = params.action || 'ping';

  if (action === 'ping') {
    return jsonResponse_({
      ok: true,
      service: 'موسوعة الأصول الحنبلية — خدمة استقبال الاقتراحات والملاحظات',
      timezone: CONFIG.TIMEZONE
    });
  }

  if (action === 'export') {
    const expectedToken = getOrCreateSyncToken_();
    if (!params.token || params.token !== expectedToken) {
      return jsonResponse_({ ok: false, error: 'Unauthorized: invalid sync token' });
    }

    const sheet = ensureSheet_();
    const values = sheet.getDataRange().getValues();
    if (values.length <= 1) {
      return jsonResponse_({ ok: true, count: 0, items: [] });
    }

    const items = values.slice(1).filter(r => String(r[0] || '').trim() !== '').map(r => ({
      refId: String(r[0] || ''),
      createdAt: formatCellDate_(r[1]),
      week: String(r[2] || ''),
      type: String(r[3] || ''),
      section: String(r[4] || ''),
      target: String(r[5] || ''),
      message: String(r[6] || ''),
      reference: String(r[7] || ''),
      name: String(r[8] || ''),
      // حماية خصوصية الزوار: لا تُصدَّر وسائل التواصل إلى المستودع العام وتبقى خاصة في جدول Google Sheets وبريد المعدّ
      contact: String(r[9] || '').trim() ? 'محفوظ بخصوصية في Google Sheets' : '',
      status: String(r[10] || 'جديد'),
      reviewNote: String(r[11] || '')
    }));

    return jsonResponse_({
      ok: true,
      exportedAt: Utilities.formatDate(new Date(), CONFIG.TIMEZONE, 'yyyy-MM-dd HH:mm'),
      count: items.length,
      items: items
    });
  }

  return jsonResponse_({ ok: false, error: 'Unknown action' });
}

/**
 * إرسال التقرير الأسبوعي مساء كل يوم سبت مع ملف Excel (.xlsx) مرفقاً بالبريد
 */
function sendWeeklySaturdayReport() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const sheet = ensureSheet_();
  const values = sheet.getDataRange().getValues();
  const rows = values.length > 1 ? values.slice(1).filter(r => String(r[0] || '').trim() !== '') : [];

  const now = new Date();
  const sevenDaysAgo = new Date(now.getTime() - 7 * 24 * 60 * 60 * 1000);
  const todayStr = Utilities.formatDate(now, CONFIG.TIMEZONE, 'yyyy-MM-dd');

  const weeklyItems = [];
  const pendingItems = [];

  rows.forEach(r => {
    const item = {
      refId: String(r[0] || ''),
      createdAt: formatCellDate_(r[1]),
      week: String(r[2] || ''),
      type: String(r[3] || ''),
      section: String(r[4] || ''),
      target: String(r[5] || ''),
      message: String(r[6] || ''),
      reference: String(r[7] || ''),
      name: String(r[8] || 'زائر'),
      contact: String(r[9] || ''),
      status: String(r[10] || 'جديد'),
      reviewNote: String(r[11] || '')
    };

    const parsedDate = parseKuwaitDate_(r[1]);
    if (parsedDate && parsedDate >= sevenDaysAgo) {
      weeklyItems.push(item);
    }
    if (item.status === 'جديد' || item.status === '') {
      pendingItems.push(item);
    }
  });

  if (weeklyItems.length === 0 && pendingItems.length === 0 && !CONFIG.SEND_EMAIL_WHEN_COMPLETELY_EMPTY) {
    Logger.log('لا توجد ملاحظات جديدة أو قيد المراجعة هذا الأسبوع — تم تخطي إرسال البريد.');
    return;
  }

  const recipient = CONFIG.OWNER_EMAIL || Session.getEffectiveUser().getEmail();
  if (!recipient) {
    throw new Error('تعذّر تحديد البريد الإلكتروني للمستلم. يرجى كتابة بريدك في CONFIG.OWNER_EMAIL.');
  }

  // تصدير جدول Google Sheets مباشرة إلى ملف Excel حقيقي (.xlsx)
  const exportUrl = 'https://docs.google.com/spreadsheets/d/' + ss.getId() + '/export?format=xlsx';
  const response = UrlFetchApp.fetch(exportUrl, {
    headers: { Authorization: 'Bearer ' + ScriptApp.getOAuthToken() },
    muteHttpExceptions: true
  });

  const attachments = [];
  if (response.getResponseCode() === 200) {
    const xlsxBlob = response.getBlob().setName('اقتراحات_وملاحظات_موسوعة_الأصول_الحنبلية_' + todayStr + '.xlsx');
    attachments.push(xlsxBlob);
  }

  const displayList = weeklyItems.length > 0 ? weeklyItems : pendingItems;
  const listTitle = weeklyItems.length > 0
    ? 'الاقتراحات والملاحظات الواردة خلال هذا الأسبوع (' + weeklyItems.length + ')'
    : 'الملاحظات السابقة التي لا تزال بانتظار المراجعة (' + pendingItems.length + ')';

  const htmlBody = buildWeeklyEmailHtml_(todayStr, rows.length, weeklyItems.length, pendingItems.length, listTitle, displayList, ss.getUrl());
  const subject = 'التقرير الأسبوعي لاقتراحات موسوعة الأصول الحنبلية (' + todayStr + ') — ' + weeklyItems.length + ' جديدة';

  MailApp.sendEmail({
    to: recipient,
    subject: subject,
    htmlBody: htmlBody,
    attachments: attachments
  });

  Logger.log('✅ تم إرسال التقرير الأسبوعي مع ملف Excel إلى: ' + recipient);
}

/* ==================== الدوال المساعدة ==================== */

function ensureSheet_() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  let sheet = ss.getSheetByName(CONFIG.SHEET_NAME);
  if (!sheet) {
    sheet = ss.insertSheet(CONFIG.SHEET_NAME);
  }
  sheet.setRightToLeft(true);

  if (sheet.getLastRow() === 0) {
    sheet.appendRow(HEADERS);
    const headerRange = sheet.getRange(1, 1, 1, HEADERS.length);
    headerRange
      .setBackground('#0f766e')
      .setFontColor('#ffffff')
      .setFontWeight('bold')
      .setFontFamily('Arial')
      .setFontSize(11)
      .setHorizontalAlignment('right')
      .setVerticalAlignment('middle')
      .setWrap(true);
    sheet.setRowHeight(1, 34);
    sheet.setFrozenRows(1);

    const widths = [150, 145, 95, 165, 180, 230, 420, 220, 140, 175, 130, 240];
    widths.forEach((w, i) => sheet.setColumnWidth(i + 1, w));

    // قائمة منسدلة لعمود حالة المراجعة
    const rule = SpreadsheetApp.newDataValidation()
      .requireValueInList(STATUS_OPTIONS, true)
      .setAllowInvalid(false)
      .build();
    sheet.getRange(2, 11, 2000, 1).setDataValidation(rule);
  }

  return sheet;
}

function styleDataRow_(sheet, rowIdx) {
  const range = sheet.getRange(rowIdx, 1, 1, HEADERS.length);
  range
    .setFontFamily('Arial')
    .setFontSize(10)
    .setHorizontalAlignment('right')
    .setVerticalAlignment('top')
    .setWrap(true);
  if (rowIdx % 2 === 0) {
    range.setBackground('#f8fafc');
  }
  // تمييز حالة "جديد" بلون تنبيهي خفيف
  sheet.getRange(rowIdx, 11).setBackground('#fef3c7').setFontColor('#92400e').setFontWeight('bold');
}

function getOrCreateSyncToken_() {
  if (CONFIG.SYNC_TOKEN && CONFIG.SYNC_TOKEN.trim() !== '') {
    return CONFIG.SYNC_TOKEN.trim();
  }
  const props = PropertiesService.getScriptProperties();
  let token = props.getProperty('SUGGESTIONS_SYNC_TOKEN');
  if (!token) {
    token = Utilities.getUuid().replace(/-/g, '') + Utilities.getUuid().replace(/-/g, '').slice(0, 12);
    props.setProperty('SUGGESTIONS_SYNC_TOKEN', token);
  }
  return token;
}

function sanitizeText_(val, maxLen) {
  return String(val || '').replace(/\r\n/g, '\n').trim().slice(0, maxLen);
}

function sanitizeCell_(val, maxLen) {
  const clean = sanitizeText_(val, maxLen);
  // حماية خلايا Excel من حقن الصيغ Formula Injection
  if (/^[=+\-@]/.test(clean)) {
    return "'" + clean;
  }
  return clean;
}

function formatCellDate_(val) {
  if (val instanceof Date) {
    return Utilities.formatDate(val, CONFIG.TIMEZONE, 'yyyy-MM-dd HH:mm');
  }
  return String(val || '');
}

function parseKuwaitDate_(val) {
  if (val instanceof Date) return val;
  const s = String(val || '').trim();
  if (!s) return null;
  const m = s.match(/^(\d{4})-(\d{2})-(\d{2})(?:\s+(\d{2}):(\d{2}))?/);
  if (!m) return null;
  return new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]), Number(m[4] || 0), Number(m[5] || 0));
}

function escapeHtml_(str) {
  return String(str || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function jsonResponse_(obj) {
  return ContentService
    .createTextOutput(JSON.stringify(obj))
    .setMimeType(ContentService.MimeType.JSON);
}

function buildWeeklyEmailHtml_(todayStr, totalCount, weekCount, pendingCount, listTitle, items, sheetUrl) {
  const rowsHtml = items.length === 0
    ? '<tr><td colspan="6" style="padding:14px;text-align:center;color:#64748b;">لا توجد ملاحظات جديدة في هذه الفترة.</td></tr>'
    : items.map(it => (
      '<tr>' +
        '<td style="padding:10px;border:1px solid #cbd5e1;white-space:nowrap;font-weight:bold;">' + escapeHtml_(it.refId) + '<br><span style="font-weight:normal;font-size:11px;color:#64748b;">' + escapeHtml_(it.createdAt) + '</span></td>' +
        '<td style="padding:10px;border:1px solid #cbd5e1;">' + escapeHtml_(it.type) + '</td>' +
        '<td style="padding:10px;border:1px solid #cbd5e1;"><strong>' + escapeHtml_(it.section) + '</strong>' + (it.target ? '<br><span style="color:#0f766e;">' + escapeHtml_(it.target) + '</span>' : '') + '</td>' +
        '<td style="padding:10px;border:1px solid #cbd5e1;line-height:1.7;">' + escapeHtml_(it.message).replace(/\n/g, '<br>') + (it.reference ? '<br><span style="color:#b45309;font-size:12px;"><strong>المرجع:</strong> ' + escapeHtml_(it.reference) + '</span>' : '') + '</td>' +
        '<td style="padding:10px;border:1px solid #cbd5e1;">' + escapeHtml_(it.name) + (it.contact ? '<br><span style="font-size:11px;color:#475569;">' + escapeHtml_(it.contact) + '</span>' : '') + '</td>' +
        '<td style="padding:10px;border:1px solid #cbd5e1;text-align:center;">' + escapeHtml_(it.status) + '</td>' +
      '</tr>'
    )).join('');

  return (
    '<div dir="rtl" style="font-family:Tahoma,Arial,sans-serif;background:#f8fafc;padding:20px;color:#0f172a;">' +
      '<div style="max-width:900px;margin:0 auto;background:#ffffff;border:1px solid #cbd5e1;border-radius:12px;overflow:hidden;">' +
        '<div style="background:#0f766e;color:#ffffff;padding:20px 24px;">' +
          '<h2 style="margin:0 0 6px 0;font-size:20px;">التقرير الأسبوعي لاقتراحات وملاحظات زوار «موسوعة الأصول الحنبلية»</h2>' +
          '<div style="font-size:13px;opacity:0.92;">تاريخ التقرير: مساء السبت ' + escapeHtml_(todayStr) + ' • مرفق ملف Excel الكامل (.xlsx)</div>' +
        '</div>' +
        '<div style="padding:20px 24px;">' +
          '<table style="width:100%;border-collapse:collapse;margin-bottom:18px;text-align:center;">' +
            '<tr>' +
              '<td style="padding:12px;background:#f0fdfa;border:1px solid #99f6e4;border-radius:8px;">' +
                '<div style="font-size:22px;font-weight:bold;color:#0f766e;">' + weekCount + '</div>' +
                '<div style="font-size:12px;color:#475569;">ملاحظات هذا الأسبوع</div>' +
              '</td>' +
              '<td style="width:10px;"></td>' +
              '<td style="padding:12px;background:#fffbeb;border:1px solid #fde68a;border-radius:8px;">' +
                '<div style="font-size:22px;font-weight:bold;color:#b45309;">' + pendingCount + '</div>' +
                '<div style="font-size:12px;color:#475569;">بانتظار المراجعة (جديد)</div>' +
              '</td>' +
              '<td style="width:10px;"></td>' +
              '<td style="padding:12px;background:#f1f5f9;border:1px solid #cbd5e1;border-radius:8px;">' +
                '<div style="font-size:22px;font-weight:bold;color:#0f172a;">' + totalCount + '</div>' +
                '<div style="font-size:12px;color:#475569;">الإجمالي الكلي بالسجل</div>' +
              '</td>' +
            '</tr>' +
          '</table>' +
          '<h3 style="margin:0 0 10px 0;font-size:15px;color:#0f766e;">' + escapeHtml_(listTitle) + '</h3>' +
          '<table style="width:100%;border-collapse:collapse;font-size:13px;">' +
            '<thead>' +
              '<tr style="background:#f1f5f9;text-align:right;">' +
                '<th style="padding:10px;border:1px solid #cbd5e1;">الرقم / التاريخ</th>' +
                '<th style="padding:10px;border:1px solid #cbd5e1;">النوع</th>' +
                '<th style="padding:10px;border:1px solid #cbd5e1;">الموضع</th>' +
                '<th style="padding:10px;border:1px solid #cbd5e1;">نص الاقتراح والملاحظة</th>' +
                '<th style="padding:10px;border:1px solid #cbd5e1;">المُرسِل</th>' +
                '<th style="padding:10px;border:1px solid #cbd5e1;">الحالة</th>' +
              '</tr>' +
            '</thead>' +
            '<tbody>' + rowsHtml + '</tbody>' +
          '</table>' +
          '<div style="margin-top:18px;padding-top:14px;border-top:1px solid #e2e8f0;font-size:13px;color:#475569;">' +
            '<a href="' + escapeHtml_(sheetUrl) + '" style="display:inline-block;padding:9px 16px;background:#0f766e;color:#ffffff;text-decoration:none;border-radius:6px;font-weight:bold;margin-left:8px;">فتح جدول Google Sheets</a>' +
            '<a href="' + escapeHtml_(CONFIG.ENCYCLOPEDIA_URL) + '" style="display:inline-block;padding:9px 16px;background:#e2e8f0;color:#0f172a;text-decoration:none;border-radius:6px;font-weight:bold;">فتح موقع الموسوعة</a>' +
          '</div>' +
        '</div>' +
      '</div>' +
    '</div>'
  );
}

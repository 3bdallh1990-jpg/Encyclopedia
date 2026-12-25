#!/usr/bin/env python3
"""Build data/tatawwur/* from the consolidated 502-issue evolution matrix JSON.
Usage: python3 scripts/build_tatawwur_data.py /path/full_502_hanbali_usul_evolution.json
"""
import json, sys, os, collections
src = sys.argv[1]
out = os.path.join(os.path.dirname(__file__), '..', 'data', 'tatawwur')
os.makedirs(out, exist_ok=True)
data = json.load(open(src, encoding='utf-8'))
VOLS = [
 ('vol1_ahkam','المجلد الأول: الأحكام','تطور_المسائل_الأصولية_عند_الحنابلة_باب_الأحكام.pdf'),
 ('vol2_adillah','المجلد الثاني: الكتاب والسنة والإجماع','تطور_المسائل_الأصولية_عند_الحنابلة_المجلد_الثاني_الكتاب_والسنة_والإجماع.pdf'),
 ('vol3_amr_nahy_aam','المجلد الثالث: الأمر والنهي والعام والتخصيص','تطور_المسائل_الأصولية_عند_الحنابلة_المجلد_الثالث_الأمر_والنهي_والعام_والتخصيص.pdf'),
 ('vol4_dalalat_naskh','المجلد الرابع: المطلق والمجمل والمفهوم والنسخ','تطور_المسائل_الأصولية_عند_الحنابلة_المجلد_الرابع_المطلق_والمجمل_والمفهوم_والنسخ.pdf'),
 ('vol5_qiyas','المجلد الخامس: القياس وقوادح العلة والجدل','تطور_المسائل_الأصولية_عند_الحنابلة_المجلد_الخامس_القياس_وقوادح_العلة_والجدل.pdf'),
 ('vol6_istidlal_ijtihad','المجلد السادس: الاستدلال والاجتهاد والتعارض والترجيح','تطور_المسائل_الأصولية_عند_الحنابلة_المجلد_السادس_الاستدلال_والاجتهاد_والتعارض_والترجيح.pdf'),
]
by = collections.defaultdict(list)
for x in data: by[x['volume_key']].append(x)
keys = {v[0] for v in VOLS}
assert set(by) == keys, set(by) ^ keys
manifest = []
for i,(k,label,pdf) in enumerate(VOLS,1):
    items = by[k]
    with open(os.path.join(out, f'vol_{i}.js'), 'w', encoding='utf-8') as f:
        f.write(f'window.TATAWWUR_REGISTER({i},')
        json.dump(items, f, ensure_ascii=False, separators=(',',':'))
        f.write(');\n')
    manifest.append({'vol':i,'key':k,'label':label,'pdf':'tatawwur_pdf/'+pdf,
      'items':[{'id':x['sub_id'],'p':x['parent_id'],'pt':x.get('parent_title',''),'c':x['category_label'],'t':x['title'],'n':len(x['entries'])} for x in items]})
with open(os.path.join(out,'manifest.js'),'w',encoding='utf-8') as f:
    f.write('window.TATAWWUR_MANIFEST=')
    json.dump(manifest, f, ensure_ascii=False, separators=(',',':'))
    f.write(';\n')
print('OK', sum(len(m['items']) for m in manifest), 'issues')

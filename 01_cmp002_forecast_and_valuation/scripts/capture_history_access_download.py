"""Preserve the downloaded workbook and reconcile raw report rows, without scope inference."""
from pathlib import Path
import json, shutil, hashlib, zipfile, xml.etree.ElementTree as E
P=Path(__file__).resolve().parents[1]
S=P/'sources/history_access_test_2026-12-08'; S.mkdir(parents=True,exist_ok=True)
D=P/'data/history_access_test_2026-12-08'
src=Path('/Users/kwu/Downloads/New Report[1].xlsx'); dst=S/'evaluate_eventanalyzer_30_candidate_test.xlsx'
if not dst.exists(): shutil.copy2(src,dst)
ns={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
with zipfile.ZipFile(dst) as z:
 ss=[''.join(x.itertext()) for x in E.fromstring(z.read('xl/sharedStrings.xml'))]
 sheets={}
 for name in ['sheet1','sheet2']:
  rows=[]
  for row in E.fromstring(z.read('xl/worksheets/'+name+'.xml')).findall('.//s:row',ns):
   cells={}
   for c in row:
    v=c.findtext('s:v','',ns)
    cells[c.attrib['r']]=''.join(ss[int(v)]) if c.attrib.get('t')=='s' else v
   rows.append({'row':int(row.attrib['r']),'cells':cells})
  sheets[name]=rows
 rels=E.fromstring(z.read('xl/worksheets/_rels/sheet1.xml.rels'))
 relationships=[dict(e.attrib) for e in rels]
records=[]
for row in sheets['sheet1'][5:]:
 n=row['row']; c=row['cells']; fields=['product_id','indication_id','event_id','product','generic','company','closing_price_date_raw','adjacent_indication','note','type1','type2','source_link']
 records.append({'source_row':n,**{k:c.get(chr(65+i)+str(n),'') for i,k in enumerate(fields)}})
events=[r for r in records if r['event_id']]
counts={'rows':len(records),'products':len({r['product'] for r in records}),'unique_event_ids':len({r['event_id'] for r in events}),'products_with_events':len({r['product'] for r in events}),'rows_without_events':len(records)-len(events),'events_with_link':sum(bool(r['source_link']) for r in events)}
assert counts==dict(rows=285,products=34,unique_event_ids=51,products_with_events=7,rows_without_events=234,events_with_link=5),counts
out={'source':str(dst.relative_to(P)),'sha256':hashlib.sha256(dst.read_bytes()).hexdigest(),'counts':counts,'warning':'Product and indication relations are not necessarily event scope. Dates are market observation dates. No PoS events promoted. Raw date serials retained.','records':records,'workbook_sheets':sheets,'relationships':relationships}
(D/'download_reconciliation.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(counts))

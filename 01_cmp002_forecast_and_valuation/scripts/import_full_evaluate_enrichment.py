"""Import the unrestricted richer export without turning vendor rows into events.

Only the raw CSV is a lossless source. Derived claims retain its 1-based CSV
record numbers (header = 1), source IDs and exact text. Independent repeating
child lists are not joined by their physical alignment in a spreadsheet row.
"""
import collections
import csv
import gzip
import hashlib
import json
import re
import sys
from pathlib import Path

from reconstruct_public_history_pilot import P, readlines, writelines, dump
from report_full_inventory import tiers, LABELS

D = P / 'data/evaluate_enrichment_2026-12-02'
S = P / 'sources/evaluate_enrichment_2026-12-02'
OLD = P / 'data/structured_resolution_pilot'
BASE = P / 'data/full_inventory_2026-12-01'
PF = ['Product', 'Generic Name', 'Research Codes', 'Other Brand Names',
      'Mechanism of Action', 'Mechanism of Action|Cmt', 'Product Comment',
      'Product Comment|Cmt', 'Routes of Admin. (Detailed) Level 1',
      'Routes of Admin. (Detailed) Level 2', 'Dosage Form', 'Therapy Type',
      'Therapy Type|Cmt', 'Reference Brand', 'Reference Brand|Cmt',
      'Technology', 'Technological Category', 'Technology Subtype Classifications',
      'Originator']
IF = ['Indication Comment', 'WW Indication Status (Current)',
      'USA Indication Status (Current)', 'FDA Approval Date (Indication)',
      'FDA Approval Date (Indication)|Cmt', 'NDA Received Date (Indication)',
      'NDA Received Date (Indication)|Cmt']
DATE_TOKEN = re.compile(r'\b(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)\s*(\d{4}|\d{2})\b', re.I)
TAG_PATTERNS = {
    'assumed_abandonment': r'assumed\s+(?:to\s+be\s+)?(?:abandon|discontinu)|not\s+mentioned\s+since',
    'stop_or_suspension_wording': r'abandon|discontinu|terminat|suspend|halt|paused|ceas|withdraw',
    'trial_failure_wording': r'fail(?:ed|ure)?|not\s+(?:achiev|meet)|did\s+not\s+meet',
    'positive_result_wording': r'met\s+(?:the\s+)?primary|achiev\w*\s+(?:the\s+)?primary|positive\s+(?:result|data)',
    'clinical_entry_wording': r'first\s+(?:patient|subject|participant)\s+(?:was\s+)?dos|initiated|commenced|enrol\w*\s+(?:first|began)',
    'forecast_wording': r'\bdue\b|\bexpect|\bplan|\bbroker|anticipat|\bschedul',
    'regulatory_permission_wording': r'IND\s+(?:approv|clear)|CTA\s+(?:approv|submit)|permission',
    'transfer_wording': r'licen[cs]|rights|acquir|divest|partner|transfer',
    'no_enrollment_wording': r'prior\s+to\s+enrol|before\s+enrol|no\s+(?:patients|subjects)\s+(?:were\s+)?enrol',
}
PATTERNS = {k: re.compile(v, re.I) for k, v in TAG_PATTERNS.items()}


def present(v):
    return v.strip().lower() not in {'', '-', '.', 'n/a', 'na', 'none'}


def facts():
    return collections.defaultdict(dict)


def add_fields(target, row, fields, n):
    for k in fields:
        if present(row[k]):
            target[k].setdefault(row[k], n)


def pack(fields):
    return {k: [{'value': v, 'first_source_record': n} for v, n in sorted(vs.items())]
            for k, vs in sorted(fields.items())}


def tags(text):
    out = [k for k, p in PATTERNS.items() if p.search(text)]
    if DATE_TOKEN.search(text):
        out.append('dated_month_token')
    return out


def dates(text):
    months = 'JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split()
    out = []
    for m in DATE_TOKEN.finditer(text):
        y = int(m[2]); y = y if y >= 100 else 2000+y if y <= 40 else 1900+y
        ym = '%04d-%02d' % (y, months.index(m[1].upper())+1)
        out.append({'verbatim_token': m[0], 'month_candidate': ym,
                    'offset': m.start(), 'before_frozen_cutoff_month': ym < '2026-11'})
    return out


def main(path):
    D.mkdir(parents=True, exist_ok=True); S.mkdir(parents=True, exist_ok=True)
    archive = S/'full_export.csv.gz'
    h = hashlib.sha256(); size = 0
    # Stream a lossless deterministic archive; retain the original download.
    with path.open('rb') as src, archive.open('wb') as dest:
        with gzip.GzipFile(filename='', mode='wb', fileobj=dest, mtime=0) as out:
            for chunk in iter(lambda: src.read(1024*1024), b''):
                h.update(chunk); size += len(chunk); out.write(chunk)
    print('Archived source', size, archive.stat().st_size, flush=True)
    products = {}; pairs = {}; listing_terms = {}; mesh = {}; diseases = {}
    row_count = ind_rows = noind_rows = 0
    anomalies = []; placeholders = collections.Counter()
    with gzip.open(archive, 'rt', encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f); fields = reader.fieldnames
        for n, r in enumerate(reader, 2):
            row_count += 1
            pid = r['Unique Product Records|Record Id']
            assert pid, ('missing product ID', n)
            p = products.setdefault(pid, {'fields': facts(), 'rows': [], 'listings': set()})
            p['rows'].append(n); p['listings'].add(r['Products|Record Id'])
            add_fields(p['fields'], r, PF, n)
            if present(r['Termination Date']):
                key = (pid, r['Products|Record Id'], r['Company'], r['Termination Date'],
                       r['Termination Date|Cmt'], r['Product Status'])
                listing_terms.setdefault(key, []).append(n)
            # MeSH is a product-level child list, never an adjacent-indication join.
            if present(r['MeSH Code']) or present(r['MeSH Term']):
                key = (pid, r['MeSH Terms (Products)|Record Id'], r['MeSH Term Profiles|Record Id'], r['MeSH Code'], r['MeSH Term'])
                mesh.setdefault(key, n)
            # An explicit indication-profile ID provides the disease association.
            if present(r['Orphanet Code']) or present(r['Orphanet Rare Disease Flag']):
                key = (r['Indication Profiles|Record Id'], r['Indication Level 3'], r['Orphanet Code'], r['Orphanet Rare Disease Flag'])
                diseases.setdefault(key, n)
            if r['Indications|Record Id'] and r['Indication Level 3']:
                ind_rows += 1
                key = (pid, r['Indication Level 3'])
                q = pairs.setdefault(key, {'fields': facts(), 'rows': [], 'claims': {}})
                q['rows'].append(n); add_fields(q['fields'], r, IF, n)
                # Preserve company/listing provenance instead of treating each
                # repeated commercial right as a separate drug-indication programme.
                claim = (r['Products|Record Id'], r['Company'], r['Indications|Record Id'],
                         r['Indication Profiles|Record Id']) + tuple(r[k] for k in IF)
                q['claims'].setdefault(claim, []).append(n)
                if r['Indication Comment'] and not present(r['Indication Comment']):
                    placeholders[r['Indication Comment']] += 1
            else:
                noind_rows += 1
                if bool(r['Indications|Record Id']) != bool(r['Indication Level 3']):
                    anomalies.append({'source_record': n, 'indication_record_id': r['Indications|Record Id'], 'label': r['Indication Level 3']})
    print('Parsed', row_count, 'rows;', len(products), 'products;', len(pairs), 'pairs', flush=True)

    product_counts = collections.Counter(); product_signals = {}
    def product_records():
        for pid, p in sorted(products.items()):
            f = p['fields']; vals = lambda k: list(f.get(k, {}))
            signals = {
                'vendor_ASO_subtype': 'Antisense oligonucleotide' in vals('Technology Subtype Classifications'),
                'vendor_intrathecal_route': 'Intrathecal' in vals('Routes of Admin. (Detailed) Level 2'),
                'vendor_reference_brand_present': bool(vals('Reference Brand')),
                'vendor_biosimilar_wording': bool(re.search('biosimilar', ' '.join(v for vs in f.values() for v in vs), re.I)),
                'vendor_construct_isotope_or_analogue_wording': bool(re.search(r'deuterat|\banalogu?e\b|\bfusion\b|modified.release', ' '.join(vals('Product Comment')+vals('Technology Subtype Classifications')), re.I)),
            }
            product_signals[pid] = signals
            for k in PF: product_counts[k] += bool(f.get(k))
            for k, v in signals.items(): product_counts[k] += v
            yield {'vendor_product_id': pid, 'source_records': p['rows'], 'vendor_listing_ids': sorted(p['listings']),
                   'vendor_fields': pack(f), 'signals': signals, 'evidence_grade': 'vendor_export_unverified',
                   'scope': 'product; fields may vary by company/listing; not indication-specific historical evidence'}
    writelines(D/'product_facts.jsonl.gz', product_records())
    writelines(D/'listing_termination_claims.jsonl.gz', (
        dict(zip(['vendor_product_id','vendor_listing_id','company','date','date_comment','product_status'], k),
             source_records=v, scope='company_product_listing', programme_failure_inferred=False)
        for k,v in sorted(listing_terms.items())))
    writelines(D/'product_mesh_associations.jsonl.gz', (
        dict(zip(['vendor_product_id','product_mesh_record_id','mesh_profile_record_id','mesh_code','mesh_term'], k),
             first_source_record=n, indication_mapping_accepted=False) for k,n in sorted(mesh.items())))
    dump(D/'vendor_disease_associations.json', [dict(zip(['indication_profile_id','indication_label','orphanet_code','vendor_rare_flag'], k),
        first_source_record=n, rare_prevalence_verified=False, scope_association_usable=bool(k[0] and k[1])) for k,n in sorted(diseases.items())])

    base_keys = {}; base_products = set(); summary = collections.Counter()
    for r in readlines(OLD/'enriched_full_inventory.jsonl.gz'):
        key = (r['vendor_product_id'], r['vendor_indication'])
        base_keys[key] = r['candidate_pair_id']; base_products.add(key[0])
    unmatched_old = sorted(set(base_keys)-set(pairs)); unmatched_new = sorted(set(pairs)-set(base_keys))
    new_products = sorted(set(products)-base_products); missing_products = sorted(base_products-set(products))
    pair_counts = collections.Counter(); tag_counts = collections.Counter(); claim_count = 0
    pair_tags = {}; pair_field_presence = {}; pair_claim_ids = {}

    def pair_records():
        nonlocal claim_count
        for key, q in sorted(pairs.items()):
            pid, indication = key; cp = base_keys.get(key)
            counts = set()
            for text in q['fields'].get('Indication Comment', {}): counts.update(tags(text))
            pair_tags[key] = sorted(counts)
            pair_field_presence[key] = [k for k in IF if q['fields'].get(k)]
            for k in IF: pair_counts[k] += bool(q['fields'].get(k))
            for k in counts: tag_counts[k] += 1
            claim_count += len(q['claims'])
            yield {'candidate_pair_id': cp, 'vendor_product_id': pid, 'vendor_indication': indication,
                'new_discovery_not_automatically_included': cp is None,
                'source_records': q['rows'], 'vendor_fields': pack(q['fields']), 'comment_screen_tags': sorted(counts),
                'scoped_claims': [dict(zip(['vendor_listing_id','company','indication_record_id','indication_profile_id']+IF, k),
                                      source_records=rs) for k,rs in sorted(q['claims'].items())],
                'analysis_event_accepted': False, 'evidence_grade': 'vendor_export_unverified'}
    writelines(D/'pair_enrichment.jsonl.gz', pair_records())

    # One exact comment per candidate pair, with text and original source location.
    def comments():
        for key,q in sorted(pairs.items()):
            for t,n in sorted(q['fields'].get('Indication Comment', {}).items()):
                cid = hashlib.sha256(('\x1f'.join(key)+'\x1f'+t).encode()).hexdigest()[:20]
                pair_claim_ids.setdefault(key, []).append(cid)
                yield {'comment_id': cid, 'candidate_pair_id': base_keys.get(key), 'vendor_product_id': key[0],
                       'indication': key[1], 'text': t, 'first_source_record': n, 'tags': tags(t),
                       'date_tokens': dates(t), 'source_snapshot_date': '2026-12-02',
                       'event_dates_and_outcomes_accepted': False,
                       'warning': 'Mixed chronology, forecasts and inferred abandonment. Month tokens are retrieval leads, not phase events.'}
    writelines(D/'comment_leads.jsonl.gz', comments())

    original_funnels = json.loads((BASE/'full_funnel_results.json').read_text())['funnels']
    screen_counts = [collections.Counter() for _ in LABELS]; old_new = []; member_rows = []
    sample = json.loads((OLD/'fixed_sample.json').read_text())['records']
    sample_ids = {x['record']['candidate_pair_id']:x for x in sample}
    sample_packets = []; missing = []; inherited_status_count = 0; retained_count = 0
    def enriched():
        nonlocal inherited_status_count, retained_count
        for r in readlines(OLD/'enriched_full_inventory.jsonl.gz'):
            retained_count += 1
            inherited_status_count += r['accepted_current_status'] is not None
            key = (r['vendor_product_id'], r['vendor_indication']); signals = product_signals.get(key[0], {})
            update = {'source_snapshot': '2026-12-02', 'matched_product': key[0] in products,
                'matched_indication_pair': key in pairs, 'product_signals': signals,
                'available_indication_fields': pair_field_presence.get(key, []),
                'comment_ids': pair_claim_ids.get(key, []), 'comment_screen_tags': pair_tags.get(key, []),
                'programme_outcome_changed': False, 'new_phase_events_accepted': 0}
            r['evaluate_enrichment'] = update
            # An explicitly labelled product subtype/route supplies a discovery
            # signal. No product-route assertion becomes an audited pair-route fact.
            screen = dict(r)
            if signals.get('vendor_ASO_subtype'): screen['aso'] = screen['gene_rna'] = True
            if signals.get('vendor_intrathecal_route'): screen['intrathecal'] = True
            mask = tiers(screen, screen['orphanet_reference'])
            before = tiers(r, r['orphanet_reference'])
            for i,v in enumerate(mask): screen_counts[i][str(v)] += 1
            member_rows.append({'candidate_pair_id':r['candidate_pair_id'], 'prior_mask':before,
                'product_signal_enriched_mask':mask, 'eligible_PoS_observation':False})
            if mask != before:
                old_new.append({'candidate_pair_id':r['candidate_pair_id'],'names':r['names'],'indication':key[1],
                    'before':before, 'after':mask, 'product_signals':signals})
            if r['candidate_pair_id'] in sample_ids:
                q = pairs.get(key, {'fields':{},'rows':[]})
                sample_packets.append({'candidate_pair_id':r['candidate_pair_id'], 'names':r['names'],
                    'indication':key[1], 'sampling':{k:v for k,v in sample_ids[r['candidate_pair_id']].items() if k!='record'},
                    'product_fields':pack(products.get(key[0],{}).get('fields',{})), 'pair_fields':pack(q['fields']),
                    'signals':signals, 'comment_tags':pair_tags.get(key,[]),
                    'prior_identity_correction':r['structured_enrichment']['identity_correction_id']})
            yield r
    writelines(D/'enriched_full_inventory.jsonl.gz', enriched())
    writelines(D/'candidate_funnel_membership.jsonl.gz', member_rows)
    dump(D/'candidate_funnel_changes.json', old_new)
    dump(D/'fixed_sample_enrichment.json', sample_packets)
    dump(D/'candidate_funnel_summary.json', {'unit':'candidate product-indication records, NOT verified programmes or PoS denominator',
        'rarity_definition':'Existing Orphanet-reference discovery screen unchanged; vendor rare flag not accepted as prevalence evidence',
        'route_definition':'At least one intrathecal route listed at product scope; does not prove every indication used this route',
        'layers':[dict(label=l, previous_pass=original_funnels['Orphanet_reference_screen'][i]['screen_pass'],
                       product_signal_enriched_pass=screen_counts[i]['True'], unknown=screen_counts[i]['None'],
                       screen_fail=screen_counts[i]['False'], PoS=None) for i,l in enumerate(LABELS)],
        'membership_changes':len(old_new)})
    reconcile = {'baseline_candidates':len(base_keys),'baseline_products':len(base_products),
        'download_products':len(products),'download_indication_pairs':len(pairs),
        'matched_baseline_pairs':len(set(base_keys)&set(pairs)),
        'unmatched_baseline_pairs':[{'candidate_pair_id':base_keys[k],'vendor_product_id':k[0],'indication':k[1],
                                    'product_present':k[0] in products} for k in unmatched_old],
        'new_pairs':[{'vendor_product_id':k[0],'indication':k[1],'names':list(products[k[0]]['fields'].get('Product',{}))} for k in unmatched_new],
        'new_product_ids':new_products,'missing_product_ids':missing_products,
        'row_scope_anomalies':anomalies}
    dump(D/'reconciliation.json', reconcile)
    coverage = {'source_rows':row_count,'indication_rows':ind_rows,'ancillary_rows':noind_rows,
        'products':len(products),'indication_pairs':len(pairs),'scoped_pair_claims':claim_count,
        'product_field_coverage':dict(product_counts),'pair_field_coverage':dict(pair_counts),
        'pair_comment_tags_nonexclusive':dict(tag_counts),'placeholder_comments_excluded':dict(placeholders),
        'termination_claims_at_company_listing_scope':len(listing_terms),
        'products_with_termination_claims':len({k[0] for k in listing_terms}),
        'product_mesh_associations':len(mesh),'vendor_disease_associations':len(diseases),
        'matched_baseline_pairs':reconcile['matched_baseline_pairs'],
        'baseline_candidates_retained':retained_count,'existing_accepted_current_statuses_retained':inherited_status_count,
        'new_accepted_outcomes':0, 'new_accepted_phase_transitions':0, 'new_PoS':None}
    dump(D/'coverage_summary.json', coverage)
    manifest = {'source_url':'https://app.evaluate.com/ux/WebReport/ReportEditor.aspx',
        'retrieved_on':'2026-12-02','original_filename':path.name,'archive':'full_export.csv.gz',
        'uncompressed_bytes':size,'uncompressed_sha256':h.hexdigest(),'compressed_bytes':archive.stat().st_size,
        'source_rows':row_count,'fields':fields,'method':'User completed manual CSV download after browser-control handoff',
        'requested_filter':'All companies, products, indications and statuses; record IDs and repeated data enabled',
        'coverage_verified_against_baseline':True,'snapshot_is_not_frozen_historical_outcome_evidence':True,
        'frozen_outcome_cutoff':'2026-11-16','publication_authorized':'User authorization 2026-11-19'}
    dump(S/'export_manifest.json', manifest)
    checks = [
        ('all 741139 source rows partitioned', row_count==741139 and ind_rows+noind_rows==row_count),
        ('no unexplained indication ID-label mismatch',not anomalies),
        ('all baseline product IDs present',not missing_products),
        ('all 199342 baseline candidates retained',retained_count==len(base_keys)==199342),
        ('only blank-indication baseline rows lack pair match',all(not k[1] for k in unmatched_old)),
        ('all 160 frozen sample records enriched',len(sample_packets)==160),
        ('all candidate funnel masks nested',all(all(m['product_signal_enriched_mask'][i] is not True or m['product_signal_enriched_mask'][i-1] is True for i in range(1,len(LABELS))) for m in member_rows)),
        ('all candidate funnel partitions reconcile',all(sum(x.values())==retained_count for x in screen_counts)),
        ('five earlier accepted statuses retained',inherited_status_count==5),
        ('no new approval/failure/phase events accepted',coverage['new_accepted_outcomes']==coverage['new_accepted_phase_transitions']==0),
    ]
    dump(D/'import_verification.json',{'checks':[{'check':k,'passed':bool(v)} for k,v in checks],
        'type':'Arithmetic, scope and retention checks; not independent scientific validation'})
    for k,v in checks: assert v,k
    print(json.dumps({'coverage':coverage, 'new_pairs':reconcile['new_pairs'],
        'unmatched_baseline_count':len(unmatched_old), 'funnel_changes':len(old_new)},indent=2),flush=True)


if __name__=='__main__':
    main(Path(sys.argv[1]))

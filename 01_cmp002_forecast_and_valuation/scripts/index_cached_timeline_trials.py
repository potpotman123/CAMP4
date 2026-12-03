"""Read only already-cached source pages referenced by timeline observations."""
import collections,gzip,json,re
from reconstruct_public_history_pilot import P,readlines,writelines,dump
D=P/'data/cached_timeline_recovery_2026-12-02'
E=P/'data/evaluate_enrichment_2026-12-02'

def main():
    targets=collections.defaultdict(set)
    for r in readlines(D/'phase_observations.jsonl.gz'):
        if r.get('source_file') and r['source_file'].endswith('.json.gz'):
            targets[r['source_file']].add(r['source_pointer'])
    for r in readlines(E/'comment_trial_links.jsonl.gz'):
        if r.get('source_file'):targets[r['source_file']].add(r['source_pointer'])
    for r in json.loads((D/'audit_source_packets.json').read_text()):
        for key in ['lower','higher','registry_record']:
            e=r.get(key,{})
            if e.get('source_file'):targets[e['source_file']].add(e['source_pointer'])
    out=[]
    for fn,pointers in sorted(targets.items()):
        with gzip.open(P/fn,'rt') as f:js=json.load(f)
        for pointer in sorted(pointers):
            s=js['studies'][int(pointer.split('/')[-1])]['protocolSection']
            im=s['identificationModule'];ds=s['designModule'];st=s['statusModule'];am=s.get('armsInterventionsModule',{})
            title=im.get('briefTitle','')+' '+im.get('officialTitle','')
            desc=s.get('descriptionModule',{}).get('briefSummary','')
            out.append({'nct_id':im['nctId'],'source_file':fn,'source_pointer':pointer,'title':title,
                'brief_summary':desc,'conditions':s.get('conditionsModule',{}).get('conditions',[]),
                'arms_interventions':am,'design':ds,'status':st,'lead_sponsor':s.get('sponsorCollaboratorsModule',{}).get('leadSponsor',{}),
                'extension_or_rollover':bool(re.search(r'\bextension\b|\broll[- ]?over\b',title+' '+desc,re.I)),
                'long_term_title':bool(re.search(r'long[- ]term',title,re.I)),
                'bioequivalence':bool(re.search(r'bioequivalen',title,re.I)),
                'healthy_title':bool(re.search(r'healthy (?:volunteers|subjects|participants|adults|males|females|men|women)',title,re.I))})
    writelines(D/'cached_trial_context.jsonl.gz',out)
    dump(D/'cached_trial_context_summary.json',{'source_pages_read':len(targets),'trial_records':len(out),'new_network_requests':0})
    print(len(out),'trial context records from',len(targets),'existing files')

if __name__=='__main__':main()

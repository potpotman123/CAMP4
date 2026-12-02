"""Join every vendor indication-approval claim to structured FDA action evidence.

Date/application corroboration is not indication-label validation. All unmatched
and future claims stay in the inventory. No PDFs downloaded or OCR performed.
"""
import collections,csv,io,json,zipfile
from reconstruct_public_history_pilot import P,readlines,writelines,dump
from clean_full_inventory import D

def main():
    products={r['vendor_product_id']:r for r in readlines(D/'product_identity_crosswalk.jsonl.gz')}
    z=zipfile.ZipFile(P/'sources/pos_nested/drugsatfda_2026-11-16.zip')
    def rows(n):return list(csv.DictReader(io.StringIO(z.read(n).decode('utf-8-sig',errors='replace')),delimiter='\t'))
    classes={r['SubmissionClassCodeID']:r['SubmissionClassCodeDescription'] or r['SubmissionClassCode'] for r in rows('SubmissionClass_Lookup.txt')}
    actions=collections.defaultdict(list);docs=collections.defaultdict(list)
    for r in rows('ApplicationDocs.txt'):
        key=(r['ApplNo'],r['SubmissionType'].strip(),r['SubmissionNo'])
        if r['ApplicationDocsTypeID'] in {'1','2','3','5','21'}:
            docs[key].append(dict(type={'1':'letter','2':'label','3':'review','5':'press release','21':'summary review'}[r['ApplicationDocsTypeID']],
                url=r['ApplicationDocsURL'],posted_date=r['ApplicationDocsDate'][:10],id=r['ApplicationDocsID']))
    for r in rows('Submissions.txt'):
        if r['SubmissionStatus']!='AP':continue
        date=r['SubmissionStatusDate'][:10]
        if not date or date>'2026-11-16':continue
        key=(r['ApplNo'],r['SubmissionType'].strip(),r['SubmissionNo'])
        actions[(r['ApplNo'],date)].append(dict(application=r['ApplNo'],date=date,submission_type=key[1],submission_number=key[2],
            submission_class=classes.get(r['SubmissionClassCodeID']),documents=docs.get(key,[])))
    cnt=collections.Counter();urls=set();out=[]
    for r in readlines(D/'cleaned_inventory.jsonl.gz'):
        ds=r['vendor_indication_approval_dates']
        if not ds:continue
        cp=r['candidate_pair_id'];prod=products[r['vendor_product_id']]
        app_types={a['application']:a['application_type'] for a in prod['regulatory_product_matches']}
        matches=[]
        for date in ds:
            for app,typ in app_types.items():
                if typ=='ANDA':continue
                for a in actions.get((app,date),[]):
                    matches.append(a)
                    urls.update(d['url'] for d in a['documents'])
        future=any(d>'2026-11-16' for d in ds)
        labels=[d for a in matches for d in a['documents'] if d['type']=='label']
        cnt['pairs_with_vendor_indication_approval_claim']+=1
        cnt['pairs_with_matching_NDA_BLA_action_date']+=bool(matches)
        cnt['pairs_with_matching_action_and_label_link']+=bool(labels)
        cnt['pairs_with_post_cutoff_claim']+=future
        out.append(dict(candidate_pair_id=cp,names=r['names'],vendor_indication=r['vendor_indication'],
            vendor_dates=ds,post_cutoff_claim=future,matching_actions=matches,
            approval_in_this_indication_validated=False,
            evidence_grade='exact vendor product alias + exact FDA action date; disease indication and formulation must be checked in linked label/letter'))
    writelines(D/'fda_indication_claim_action_links.jsonl.gz',out)
    dump(D/'fda_action_linkage_summary.json',dict(counts=dict(cnt),unique_document_urls=len(urls),
        confirmed_indication_approvals_added=0,source='sources/pos_nested/drugsatfda_2026-11-16.zip',
        limitation='No-date-match is not rejection of the approval. Drugs@FDA coverage, application identity, historical records and indication dates can be incomplete. Label validation is still required; a labeling/manufacturing action is not automatically an efficacy approval.'))
    print((D/'fda_action_linkage_summary.json').read_text())

if __name__=='__main__':main()

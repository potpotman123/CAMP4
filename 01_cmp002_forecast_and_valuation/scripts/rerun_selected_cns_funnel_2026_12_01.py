"""Rerun the frozen selected panel, broaden genetic CNS -> CNS, audit modality.

DO NOT add the 467 stop-selected records to its denominator. Not the unfinished
all-drugs/all-rare pair study. Prior observations and approvals remain immutable.
"""
import collections, copy, datetime as dt, hashlib, json
from pathlib import Path
P=Path(__file__).resolve().parents[1]
D=P/'data/programme_histories_467_2026-12-01'
OLD=P/'data/evaluate_primary_followup'
CUTOFF=dt.date(2026,11,16)
HORIZONS=[3,5,8,10,12]

def estimate(rs,key='time'):
    survival=1.;curve=[]
    for t in sorted({r[key] for r in rs if r['approval']}):
        risk=sum(r[key]>=t-1e-10 for r in rs)
        events=sum(r['approval'] and abs(r[key]-t)<1e-10 for r in rs)
        survival*=1-events/risk
        curve.append(dict(years=t,risk_set=risk,approvals=events,estimate=1-survival))
    out=[]
    for h in HORIZONS:
        supported=bool(rs) and h<=max(r[key] for r in rs)
        prior=[c for c in curve if c['years']<=h]
        out.append(dict(years=h,estimate=(prior[-1]['estimate'] if prior else 0.) if supported else None,
            unapproved_observed_through_h=sum(r[key]>=h for r in rs),
            approvals_observed_within_h=sum(r['approval'] and r[key]<=h for r in rs),
            supported=supported))
    return {'n':len(rs),'curve':curve,'horizons':out}

def describe(rs):
    x=estimate(rs)
    for h,a,b in zip(x['horizons'],estimate(rs,'time_early_entry')['horizons'],estimate(rs,'time_late_entry')['horizons']):
        h['earliest_entry_scenario']=a['estimate'];h['latest_entry_scenario']=b['estimate']
        eligible=[r for r in rs if (CUTOFF-dt.date.fromisoformat(r['entry_midpoint'])).days/365.25>=h['years']]
        # Fixed mature-entry cohort counts every old entrant, not only survivors.
        h['mature_entry_cohort_n']=len(eligible)
        h['mature_cohort_approvals_by_h']=sum(r['approval'] and r['time']<=h['years'] for r in eligible)
        h['mature_cohort_fraction']=h['mature_cohort_approvals_by_h']/len(eligible) if eligible else None
    x.update(status_counts=dict(collections.Counter(r['status'] for r in rs)),
        observed_approved_fraction=sum(r['approval'] for r in rs)/len(rs) if rs else None,
        members=[r['cluster'] for r in rs],
        unresolved_outcomes=[r['cluster'] for r in rs if r['status']=='unknown'])
    return x

def main():
    original=json.loads((OLD/'observations.json').read_text());rows=copy.deepcopy(original)
    changes=[]
    for r in rows:
        r['audit_CNS']=r['flags']['genetic_cns'] or any(i in {'ALS','NCL','Niemann-Pick C1'} for i in r['selected_indications'])
        if r['audit_CNS'] and not r['flags']['genetic_cns']:
            changes.append(dict(cluster=r['cluster'],change='include in CNS without inherited-genetic restriction',indications=r['selected_indications']))
        if r['cluster'] in {'biib105','qrl201'}:
            r['audit_ASO']=True;r['audit_intrathecal_ASO']=True
            r['audit_restoration_ASO']=r['cluster']=='qrl201'
            changes.append(dict(cluster=r['cluster'],change='ASO and intrathecal classification explicitly audited outside prior genetic-CNS set',
                deficient_protein_restoration=r['audit_restoration_ASO'],
                sources=['sources/pos_completion/als_history_'+('BIIB105' if r['cluster']=='biib105' else 'QRL-201')+'.json',
                    'sources/programme_histories_467_2026-12-01/disclosures/'+('biib105_stop' if r['cluster']=='biib105' else 'qrl201_2024_nonconf')+'.meta.json']))
    tiers=[('S1_selected_rare','Selected rare-disease panel; not all rare diseases',lambda r:True),
        ('S2_CNS','Within selected panel: CNS disease',lambda r:r['audit_CNS']),
        ('S3_CNS_genetic_medicine','CNS + genetic medicine',lambda r:r['audit_CNS'] and r['flags']['genetic_medicine']),
        ('S4_CNS_ASO','CNS + genetic medicine + ASO',lambda r:r['audit_CNS'] and r['flags']['genetic_medicine'] and r['audit_ASO']),
        ('S5_CNS_IT_ASO','Above + intrathecal administration',lambda r:r['audit_CNS'] and r['flags']['genetic_medicine'] and r['audit_intrathecal_ASO']),
        ('S6_restoration','Above + deficient-protein restoration',lambda r:r['audit_CNS'] and r['flags']['genetic_medicine'] and r['audit_intrathecal_ASO'] and r['audit_restoration_ASO']),
        ('S7_closest','Above + closest neurodevelopmental rationale',lambda r:r['audit_CNS'] and r['flags']['genetic_medicine'] and r['audit_intrathecal_ASO'] and r['audit_restoration_ASO'] and r['closest4'])]
    result={}
    prior_members=None
    for key,label,f in tiers:
        rs=[r for r in rows if f(r)];members={r['cluster'] for r in rs}
        if prior_members is not None:assert members<=prior_members
        prior_members=members
        result[key]=dict(label=label,all_2010_2024=describe(rs),recent_2015_2024=describe([r for r in rs if r['entry_year']>=2015]),
            recent_2020_2024=describe([r for r in rs if r['entry_year']>=2020]))
    old=json.loads((OLD/'funnel_results.json').read_text())
    legacy_filters=[lambda r:True,lambda r:r['flags']['genetic_cns'],
        lambda r:r['flags']['genetic_cns'] and r['flags']['genetic_medicine'],
        lambda r:r['flags']['genetic_cns'] and r['audit_intrathecal_ASO'],
        lambda r:r['flags']['genetic_cns'] and r['audit_restoration_ASO'],lambda r:r['closest4']]
    replication=[]
    for (key,v),f in zip(old.items(),legacy_filters):
        rs=[r for r in original if f(r)];fit=estimate(rs)
        assert len(rs)==v['n'],key
        for x,y in zip(fit['horizons'],v['main']['horizons']):
            assert (x['estimate'] is None and y['estimate'] is None) or (x['estimate'] is not None and y['estimate'] is not None and abs(x['estimate']-y['estimate'])<1e-12),(key,x,y)
        replication.append(dict(tier=key,n=len(rs),exact_numerical_reproduction=True))
    out=dict(cutoff=str(CUTOFF),unit='319 selected molecule clusters with inherited selected indication(s); NOT complete drug-indication pairs',
        earliest_entry_window='2010-2024 inherited',
        incomplete_top_layers={'all_drugs':'not yet adjudicated','all_rare_diseases':'not yet adjudicated'},
        status_or_date_changes=0,new_stop_selected_samples_added=0,
        method='Administrative-censoring approval product-limit estimate; failed programmes retained as nonapprovals through cutoff; no lifetime extrapolation.',
        main_estimand='Approval within h years from inherited clinical-entry proxy; not preclinical eventual PoS',
        assumptions=['Approval ascertainment in selected scope complete through cutoff (inherited, not universally re-audited this turn).',
            'Entry-era observation duration independent of latent approval time within a layer; recent subgroup outputs expose sensitivity.',
            'Entry intervals remain heterogeneous historical proxies; no replacement with enrollment or restart dates.',
            'Nested layers are dependent; no independent weighted blend.',
            'Small tail risk sets are disclosed. No new confidence interval fit; prior intervals do not transfer to new CNS masks.'],
        cns_rule='Includes non-inherited ALS and central neurodegenerative NCL/Niemann-Pick C1. Peripheral muscular disorders and somatic/metabolic indications without explicit CNS scope remain outside this CNS-disease filter. This is not every neurology/psychiatry drug.',
        alzheimer_analysis='Not supported: the selected panel contains no Alzheimer disease cohort. Cannot estimate how much Alzheimer explains a broader neurology success-rate penalty.',
        qrl201_rule='Protein restoration via STMN2 splice correction qualifies for broad restoration tier; adult ALS does not qualify as closest developmental haploinsufficiency peer.',
        funnel=result,classification_changes=changes,legacy_replication=replication)
    for name,obj in [('selected_panel_rerun',out),('selected_panel_rerun_observations',rows)]:
        (D/(name+'.json')).write_text(json.dumps(obj,indent=2)+'\n')
    assert len(rows)==319 and sum(r['approval'] for r in rows)==42
    assert [r['cluster'] for r in rows]==[r['cluster'] for r in original]
    for r,oldr in zip(rows,original):
        for key in ['entry_interval','endpoint_date','approval','status','time']:assert r[key]==oldr[key]
    (D/'funnel_verification.json').write_text(json.dumps(dict(passed=True,
        checks=['all six legacy layers exactly reproduced','all new layers nested','319 observations and42approvals preserved',
            'no historical dates/statuses altered','no stop-selected samples appended','mature entry comparator includes every eligible old entrant'],
        input_sha256={str(f.relative_to(P)):hashlib.sha256(f.read_bytes()).hexdigest() for f in [OLD/'observations.json',OLD/'funnel_results.json',Path(__file__)]}),indent=2)+'\n')
    for k,v in result.items():
        x=v['all_2010_2024'];h=next(h for h in x['horizons'] if h['years']==10)
        print(k,x['n'],x['status_counts'],'10y',h['estimate'],'tail',h['unapproved_observed_through_h'],'mature',h['mature_cohort_fraction'],h['mature_entry_cohort_n'])

if __name__=='__main__':main()

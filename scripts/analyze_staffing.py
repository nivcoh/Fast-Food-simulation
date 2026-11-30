"""Compute replication-level t intervals from actual Arena experiment reports."""
from pathlib import Path
import argparse
import itertools
import json
import math
import re
import statistics
from functools import lru_cache

ROOT=Path(__file__).resolve().parents[1]/'restaurant_project/experiments'
PLAN=json.loads((ROOT/'experiment_plan.json').read_text())
RESOURCES=['DT Order Takers','DT Cashier','Counter Cashier','Shared Expediter','DT Pickup Window']
WAIT=['drive_mean_wait_minutes','walk_mean_wait_minutes','mix_weighted_mean_wait_minutes']
QUEUES=['DT Order','DT Pay','DT Pickup','Walk Order And Pay','Walk Food Handoff']


def betacf(a,b,x):
    qab=a+b;qap=a+1;qam=a-1;c=1.;d=1.-qab*x/qap
    d=1./max(d,1e-300);h=d
    for m in range(1,501):
        aa=m*(b-m)*x/((qam+2*m)*(a+2*m))
        d=1+aa*d;c=1+aa/c
        if abs(d)<1e-300:d=1e-300
        if abs(c)<1e-300:c=1e-300
        d=1/d;h*=d*c
        aa=-(a+m)*(qab+m)*x/((a+2*m)*(qap+2*m))
        d=1+aa*d;c=1+aa/c
        if abs(d)<1e-300:d=1e-300
        if abs(c)<1e-300:c=1e-300
        d=1/d;delta=d*c;h*=delta
        if abs(delta-1)<3e-14:return h
    raise AssertionError('Incomplete beta did not converge')


def ibeta(a,b,x):
    if x<=0:return 0.
    if x>=1:return 1.
    bt=math.exp(math.lgamma(a+b)-math.lgamma(a)-math.lgamma(b)+a*math.log(x)+b*math.log1p(-x))
    if x<(a+1)/(a+b+2):return bt*betacf(a,b,x)/a
    return 1-bt*betacf(b,a,1-x)/b


@lru_cache(maxsize=128)
def t_quantile(p,df):
    assert .5<p<1 and df>0
    def cdf(t):return 1-.5*ibeta(df/2,.5,df/(df+t*t))
    lo=0.;hi=1.
    while cdf(hi)<p:hi*=2
    for _ in range(85):
        mid=(lo+hi)/2
        if cdf(mid)<p:lo=mid
        else:hi=mid
    return (lo+hi)/2


def ci(values,alpha=.05):
    assert len(values)>1 and all(math.isfinite(x) for x in values)
    n=len(values);mean=statistics.mean(values);sd=statistics.stdev(values)
    half=t_quantile(1-alpha/2,n-1)*sd/math.sqrt(n)
    return {'n':n,'mean':mean,'sample_sd':sd,'low':mean-half,'high':mean+half,'half_width':half,'alpha':alpha}


def parse_report(path,reps,weights):
    text=path.read_text(errors='replace')
    assert 'Simulation run complete.' in text,path
    sections=re.split(r'Summary for Replication \d+ of \d+',text)[1:]
    assert len(sections)==reps,(path,len(sections),reps)
    rows=[]
    for i,s in enumerate(sections,1):
        s=re.split(r'Output Summary for \d+ Replications',s)[0]
        def fields(name):
            match=re.search(r'^'+re.escape(name)+r'\s+([^\r\n]+)',s,re.M)
            assert match,(path,i,name)
            return match[1].split()
        def num(name):return float(fields(name)[0])
        nd=int(num('DT Order Takers.NumberSeized'));nw=int(num('Counter Cashier.NumberSeized'))
        assert nd>0 and nw>0,'Empty-channel replication needs explicit missing-outcome handling'
        assert nd==num('DT Cashier.NumberSeized')==num('DT Pickup Window.NumberSeized')
        assert num('Shared Expediter.NumberSeized')==num('System.NumberOut')==nd+nw
        for entity,n in [('Drive Thru Customer',nd),('Walk In Customer',nw)]:
            for metric in ['VATime','WaitTime','TotalTime']:
                assert int(fields(entity+'.'+metric)[-1])==n
            assert abs(num(entity+'.TotalTime')-num(entity+'.WaitTime')-num(entity+'.VATime'))<.003
            assert float(fields(entity+'.WIP')[-1])==0
        end=float(re.search(r'Replication ended at time\s*:\s*([\d.]+)',s)[1])
        assert 60<=end<10000
        dt=num('Drive Thru Customer.WaitTime');walk=num('Walk In Customer.WaitTime')
        row={'replication':i,'drive_customers':nd,'walk_customers':nw,'end_minutes':end,
             'drive_mean_wait_minutes':dt,'walk_mean_wait_minutes':walk,
             'mix_weighted_mean_wait_minutes':weights['drive']*dt+weights['walk']*walk,
             'drive_mean_service_minutes':num('Drive Thru Customer.VATime'),
             'walk_mean_service_minutes':num('Walk In Customer.VATime')}
        # Counts and service means are retained to verify matched workloads.
        for resource in RESOURCES:
            value=num(resource+'.ScheduledUtilization');assert 0<=value<=1
            row['util_'+resource]=value
        for queue in QUEUES:
            row['queue_wait_'+queue]=num(queue+'.Queue.WaitingTime')
        assert abs(row['drive_mean_wait_minutes']-sum(row['queue_wait_'+q] for q in QUEUES[:3]))<.003
        assert abs(row['walk_mean_wait_minutes']-sum(row['queue_wait_'+q] for q in QUEUES[3:]))<.003
        rows.append(row)
    return rows


def analyze_group(group):
    data={p:parse_report(ROOT/group['id']/(p+'.out'),group['replications'],group['weights']) for p in group['policies']}
    base=data['S0']
    for p,rows in data.items():
        for a,b in zip(base,rows):
            assert a['drive_customers']==b['drive_customers'] and a['walk_customers']==b['walk_customers'],('CRN arrival mismatch',group['id'],p,a['replication'])
            for metric in ['drive_mean_service_minutes','walk_mean_service_minutes']:
                assert abs(a[metric]-b[metric])<.0002,('CRN service mismatch',group['id'],p,a['replication'],metric,a[metric],b[metric])
    summaries={p:{metric:ci([r[metric] for r in rows]) for metric in WAIT+['util_'+r for r in RESOURCES]+['queue_wait_'+q for q in QUEUES]} for p,rows in data.items()}
    pairs=list(itertools.combinations(group['policies'],2));family_size=len(pairs)*len(WAIT)
    comparisons=[]
    for first,second in pairs:
        for metric in WAIT:
            values=[b[metric]-a[metric] for a,b in zip(data[first],data[second])]
            comparisons.append({'first':first,'second':second,'metric':metric,
                                'difference_definition':'second minus first; negative wait difference favors second',
                                'pointwise_95':ci(values),
                                'simultaneous_95_bonferroni':ci(values,.05/family_size)})
    return {'configuration':group,'paired_input_checks_passed':True,'comparison_family_size':family_size,'summaries':summaries,'comparisons':comparisons,'replications':data}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--pilot',action='store_true');args=parser.parse_args()
    assert abs(t_quantile(.975,1)-12.7062047364)<1e-7
    assert abs(t_quantile(.975,29)-2.0452296421)<1e-8
    groups=[g for g in PLAN['groups'] if (g['id']=='pilot')==args.pilot]
    result={g['id']:analyze_group(g) for g in groups}
    target=ROOT/('pilot_analysis.json' if args.pilot else 'staffing_results.json')
    target.write_text(json.dumps({'plan':PLAN,'results':result},indent=2),encoding='utf-8')
    print('PASSED native report/conservation checks and matched-input checks')
    for name,g in result.items():
        print(name)
        for p,s in g['summaries'].items():
            print(p, 'DT wait',round(s[WAIT[0]]['mean']*60,2),'s; walk wait',round(s[WAIT[1]]['mean']*60,2),'s; weighted',round(s[WAIT[2]]['mean']*60,2),'s')
    print('Written',target)

"""Create report-ready tables/figures from reviewed native Arena results.
Run with a Python environment containing matplotlib; the analysis uses only
the standard library and is performed separately in analyze_staffing.py.
"""
from pathlib import Path
import json
import math
import os
os.environ.setdefault('MPLCONFIGDIR',str(Path(__file__).resolve().parents[1]/'tmp/matplotlib'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]/'restaurant_project/experiments'
obj=json.loads((ROOT/'staffing_results.json').read_text())
plan=obj['plan'];groups=obj['results'];main=groups['main']
policies={p['id']:p for p in plan['policies']}
ids=list(main['summaries'])
short={'S0':'Baseline (5 staff)','S1':'+1 counter cashier (6)','S2':'+1 expediter (6)','S3':'+1 counter and expediter (7)','S4':'Reallocate to counter (5)'}
colors={'S0':'#526274','S1':'#1769aa','S2':'#16837c','S3':'#7549a7','S4':'#b66718'}
waits=['drive_mean_wait_minutes','walk_mean_wait_minutes','mix_weighted_mean_wait_minutes']
def interval(c,scale=1,digits=1):
    return f'{c["mean"]*scale:.{digits}f} [{c["low"]*scale:.{digits}f}, {c["high"]*scale:.{digits}f}]'
def comparison(group,a,b,metric):
    return next(c for c in group['comparisons'] if c['first']==a and c['second']==b and c['metric']==metric)

lines=['GROUP 191 - STAFFING EXPERIMENT FINDINGS','',
       'All results below come from actual Arena runs of copies of FF_V2.doe.',
       'They are conditional simulation findings, not measured restaurant effects.','',
       'MAIN COMPARISON: 500 replications per staffing policy',
       'Staffing order is DT order takers / DT cashier / counter cashiers / shared expediters.',
       'The physical pickup window stays at one and is not counted as an employee.','']
for p in ids:
    policy=policies[p];caps=policy['capacities']
    layout='/'.join(str(caps[k]) for k in ['DT Order Takers','DT Cashier','Counter Cashier','Shared Expediter'])
    lines.append(f'{p}: {policy["label"]}; {policy["employees"]} employees; {layout}')
lines+=['','CUSTOMER QUEUE WAIT: mean [pointwise 95% CI], seconds',
        f'{"Policy":<8}{"Drive-thru":<29}{"Walk-in":<29}Expected-mix weighted']
for p in ids:
    s=main['summaries'][p]
    lines.append(f'{p:<8}{interval(s[waits[0]],60):<29}{interval(s[waits[1]],60):<29}{interval(s[waits[2]],60)}')
lines+=['','BASELINE WAIT BY STAGE: mean [pointwise 95% CI], seconds']
for q in ['DT Order','DT Pay','DT Pickup','Walk Order And Pay','Walk Food Handoff']:
    lines.append(f'  {q}: {interval(main["summaries"]["S0"]["queue_wait_"+q],60)}')
lines+=['','SERVER POOL UTILIZATION: mean [pointwise 95% CI], percent',
        'Average occupied time per available unit, over the full replication including drain.']
for role in ['DT Order Takers','DT Cashier','Counter Cashier','Shared Expediter','DT Pickup Window']:
    lines+=['',role+(' (physical facility, not an employee)' if role=='DT Pickup Window' else '')]
    for p in ids:lines.append(f'  {p}: {interval(main["summaries"][p]["util_"+role],100)}%')
lines+=['','PAIRED DIFFERENCES VERSUS BASELINE',
        'Values are alternative minus baseline, seconds; negative means less waiting.',
        'Intervals below have Bonferroni simultaneous 95% coverage for all 30',
        'main comparisons (10 policy pairs x 3 waiting outcomes).','']
for p in ids[1:]:
    lines.append(p+': '+policies[p]['label'])
    for metric,label in zip(waits,['Drive-thru','Walk-in','Expected-mix weighted']):
        c=comparison(main,'S0',p,metric)['simultaneous_95_bonferroni']
        lines.append(f'  {label}: {interval(c,60)}')

counter=comparison(main,'S0','S1',waits[1])['simultaneous_95_bonferroni']
dt_counter=comparison(main,'S0','S1',waits[0])['simultaneous_95_bonferroni']
overall=comparison(main,'S0','S1',waits[2])['simultaneous_95_bonferroni']
reallocation=comparison(main,'S0','S4',waits[2])['simultaneous_95_bonferroni']
both_increment=comparison(main,'S1','S3',waits[2])['simultaneous_95_bonferroni']
one_person=comparison(main,'S1','S2',waits[2])['simultaneous_95_bonferroni']
assert one_person['low']>0, 'Review the one-person recommendation before exporting'
lines+=['','INTERPRETATION FOR THE FINAL REPORT',
    'If one additional employee and a second counter position are available, the',
    'counter-cashier addition gives the larger waiting reduction of the two tested',
    'one-person additions under baseline assumptions.',
    f'The expediter-only policy has {one_person["mean"]*60:.1f} seconds more weighted',
    f'waiting than the counter-only addition (simultaneous 95% interval '
    f'{one_person["low"]*60:.1f} to {one_person["high"]*60:.1f} seconds).',
    f'Adding one counter cashier changes walk-in mean waiting by {counter["mean"]*60:.1f} seconds '
    f'(simultaneous 95% interval {counter["low"]*60:.1f} to {counter["high"]*60:.1f}).',
    f'The corresponding drive-thru change is {dt_counter["mean"]*60:.1f} seconds '
    f'({dt_counter["low"]*60:.1f} to {dt_counter["high"]*60:.1f}).',
    f'The fixed-demand-mix weighted change is {overall["mean"]*60:.1f} seconds '
    f'({overall["low"]*60:.1f} to {overall["high"]*60:.1f}).',
    f'Reallocating an order taker to the counter at unchanged headcount changes weighted waiting '
    f'by {reallocation["mean"]*60:.1f} seconds '
    f'({reallocation["low"]*60:.1f} to {reallocation["high"]*60:.1f}).',
    f'Adding an expediter on top of the extra counter cashier changes weighted waiting by '
    f'{both_increment["mean"]*60:.1f} seconds '
    f'({both_increment["low"]*60:.1f} to {both_increment["high"]*60:.1f}).',
    'Do not infer economic optimality without labor costs and a value for customer time.',
    'All scenarios drain admitted demand, so eventual completion counts are matched.',
    'These runs do not establish a revenue gain or a higher total number served.',
    'Different handoff timing can affect drive-thru waiting even when customer counts',
    'and realized service workloads are matched; faster counter service does not',
    'guarantee that every other queue improves.','',
    'WALK-IN DEMAND SENSITIVITY: 200 replications per policy per group',
    'DT demand stays 42.768/hour. Walk demand is 11.616/hour or 34.848/hour.',
    'Weighted waits use each demand group\'s own expected channel proportions.']
for name in ['walk_low','walk_high']:
    g=groups[name];lines+=['',name]
    for p in g['summaries']:
        s=g['summaries'][p]
        lines.append(f'  {p}: DT {interval(s[waits[0]],60)}; walk {interval(s[waits[1]],60)}; weighted {interval(s[waits[2]],60)} seconds')
    for p in ['S1','S4']:
        c=comparison(g,'S0',p,waits[2])['simultaneous_95_bonferroni']
        lines.append(f'  Weighted difference {p} minus S0: {interval(c,60)} seconds (separate 9-comparison simultaneous family).')
low_realloc=comparison(groups['walk_low'],'S0','S4',waits[2])['simultaneous_95_bonferroni']
high_realloc=comparison(groups['walk_high'],'S0','S4',waits[2])['simultaneous_95_bonferroni']
lines+=['','SENSITIVITY INTERPRETATION']
if low_realloc['low']>0 and high_realloc['high']<0:
    lines+=['The same-headcount reallocation conclusion reverses between low and high',
            'assumed walk-in demand: it increases weighted waiting in the low-demand',
            'case but decreases it in the high-demand case. It still trades drive-thru',
            'waiting against walk-in waiting. Validate the channel mix before treating',
            'that reallocation as a general operational recommendation.']
for name in ['walk_low','walk_high']:
    c=comparison(groups[name],'S0','S1',waits[2])['simultaneous_95_bonferroni']
    lines.append(f'Counter addition, {name}: '+('weighted waiting reduction remains supported by the within-group simultaneous interval.' if c['high']<0 else 'review the interval before claiming a weighted waiting reduction.'))
lines+=['','STATISTICAL METHOD',
    'Each replication admits orders for 60 minutes from an empty initial system and',
    'then drains all admitted orders. No warm-up observations are removed.',
    'One channel mean wait and one time-average utilization per role are taken',
    'from each replication. Customers within an hour are not treated as independent.',
    'Marginal CI: sample mean +/- t_(1-alpha/2,n-1) * sample SD / sqrt(n).',
    'Paired CI: apply the same formula to per-replication second-minus-first differences.',
    'Main comparison family: 30 intervals, each computed with alpha=0.05/30.',
    'Sensitivity groups each have a separate family of 9 comparisons.',
    'All are approximate t intervals for mean replication outcomes. They are not',
    'prediction intervals covering 95% of individual customer waits.',
    'Expected-mix wait is a fixed-rate weighted average of the two channel means',
    'within each replication, then averaged across replications. It is not a',
    'pooled-customer estimator or an unweighted average of the two channels.',
    'Inputs use dedicated streams, and all service durations are sampled at admission.',
    'Corresponding policies have matching arrival counts and service workload means',
    'in every replication. Streams advance between replications; scenarios restart',
    'from the same documented initial seeds. Pilot runs are excluded from final CIs.',
    't quantiles were calculated by numerical inversion of the Student t CDF and',
    'checked against known 1- and 29-degree-of-freedom reference quantiles.','',
    'ASSUMPTIONS AND LIMITS',
    'The source is FDOT 2024 Appendix B site 15 (Palm Bay), not a proven alias for',
    'the earlier summary-table site. See ../v2/README_V2.txt and service_inputs.json.',
    'Walk-in rate, service proxies and staffing assignments remain assumptions.',
    'Adding a counter cashier assumes another usable counter position. An extra',
    'expediter does not create an extra pickup window.',
    'Expediter occupancy can include waiting for food and is not observed active labor.',
    'All utilization denominators include the drain period; they are not restricted',
    'to the 60-minute arrival window. Policies can have different drain durations.',
    'Thus an unchanged role can show a slightly higher utilization when another',
    'staffing change shortens the drain; that does not imply a larger service workload.',
    'The model has no detailed kitchen, lane blocking, abandonment or initial lunch queue.',
    'Confidence intervals describe simulation uncertainty conditional on these inputs.',
    'They exclude input-fit and structural uncertainty. The demand sensitivity does',
    'not resolve all uncertainty in walk-in service or staffing assumptions.','',
    'FILES AND REPRODUCTION',
    'experiment_plan.json: policies, seeds, metrics, comparison families and assumptions.',
    'staffing_results.json: all replication metrics, marginal CIs and paired comparisons.',
    'main/S0.doe through main/S4.doe: saved native Arena policy models.',
    'walk_low/ and walk_high/: saved demand-sensitivity models and native reports.',
    'Every .out file is actual Arena output. The analysis validates conservation,',
    'tally counts, no unfinished orders, and matched service/arrival inputs.',
    'scripts/staffing_experiments.ps1 runs Arena; scripts/analyze_staffing.py computes',
    'the intervals; scripts/export_staffing_findings.py creates these notes and figures.',
    'Course connection: supplied Module 10 transcript covers independent replications,',
    'paired confidence intervals and common random numbers.',
    'Disclose the assistance used for experiment design, automation and analysis',
    'in accordance with the project\'s generative-AI citation requirement.',
]
(ROOT/'staffing_findings.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8')

plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False})
fig,axes=plt.subplots(1,2,figsize=(12,5.2),sharey=True)
common_max=max(main['summaries'][p][metric]['high']*60 for p in ids for metric in waits[:2])
for ax,metric,title in zip(axes,waits[:2],['Drive-thru customers','Walk-in customers']):
    hi=common_max
    for y,p in enumerate(ids):
        c=main['summaries'][p][metric];value=c['mean']*60
        ax.errorbar(value,y,xerr=c['half_width']*60,fmt='o',markersize=7,capsize=4,color=colors[p],elinewidth=1.7)
        ax.text(c['high']*60+hi*.025,y,f'{value:.1f} s',va='center',fontsize=9,color=colors[p])
    ax.set_xlim(0,hi*1.25);ax.set_title(title,fontweight='bold',pad=12)
    ax.set_xlabel('Mean queue waiting time (seconds)');ax.grid(axis='x',color='#e0e5eb',linewidth=.7)
    ax.set_yticks(range(len(ids)));ax.set_yticklabels([short[p] for p in ids]);ax.set_axisbelow(True)
axes[0].invert_yaxis()
fig.suptitle('Customer waiting under five staffing policies',fontsize=15,fontweight='bold',x=.55)
fig.text(.01,.025,'500 replications per policy. Bars: pointwise 95% confidence intervals for mean replication outcomes.\n60-minute admissions from empty, followed by drain. Results depend on the documented input and staffing assumptions.',fontsize=8,color='#444')
fig.tight_layout(rect=(0,.13,1,.94))
for ext in ['png','svg']:fig.savefig(ROOT/('waiting_confidence_intervals.'+ext),dpi=220,facecolor='white')
plt.close(fig)

fig,axes=plt.subplots(1,4,figsize=(14,5.1),sharey=True)
for ax,role in zip(axes,['DT Order Takers','DT Cashier','Counter Cashier','Shared Expediter']):
    for y,p in enumerate(ids):
        c=main['summaries'][p]['util_'+role]
        ax.errorbar(c['mean']*100,y,xerr=c['half_width']*100,fmt='o',markersize=6,capsize=3,color=colors[p])
    ax.set_xlim(0,100);ax.set_title(role,fontweight='bold',fontsize=10);ax.set_xlabel('Utilization (%)')
    ax.set_yticks(range(len(ids)));ax.set_yticklabels([short[p] for p in ids]);ax.grid(axis='x',color='#e0e5eb',linewidth=.7);ax.set_axisbelow(True)
axes[0].invert_yaxis()
fig.suptitle('Average utilization per employee capacity unit',fontsize=15,fontweight='bold',x=.56)
fig.text(.01,.025,'500 replications per policy; pointwise 95% confidence intervals. Denominator includes the drain period.\nExpediter utilization is assumed committed handoff time, which can include food waiting; it is not observed hands-on labor.',fontsize=8,color='#444')
fig.tight_layout(rect=(0,.13,1,.94))
for ext in ['png','svg']:fig.savefig(ROOT/('utilization_confidence_intervals.'+ext),dpi=220,facecolor='white')
plt.close(fig)
print('Created staffing_findings.txt and waiting/utilization figures (PNG and SVG)')

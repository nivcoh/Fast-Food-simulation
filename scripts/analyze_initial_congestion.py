"""Analyze native Arena initial-order stress tests using existing checked methods."""
from pathlib import Path
import json
import analyze_staffing as stats
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'restaurant_project/submission_support'
OUT.mkdir(exist_ok=True)
plan=stats.PLAN
groups=[g for g in plan['groups'] if g['id'].startswith('initial_')]
result={g['id']:stats.analyze_group(g) for g in groups}
main=json.loads((stats.ROOT/'staffing_results.json').read_text())['results']['main']
for name,g in result.items():
    initial=g['configuration']['initial_orders']
    for p,rows in g['replications'].items():
        for a,b in zip(main['replications'][p],rows):
            assert b['drive_customers']==a['drive_customers']+initial['drive'], (name,p,b['replication'],'initial DT count')
            assert b['walk_customers']==a['walk_customers']+initial['walk'], (name,p,b['replication'],'initial walk count')
def fmt(c,scale=60):return f'{scale*c["mean"]:.1f} [{scale*c["low"]:.1f}, {scale*c["high"]:.1f}]'
lines=['INITIAL CONGESTION CHECK - GROUP 191','',
       'Question: does the staffing recommendation change if orders are already present',
       'at the beginning of the lunch study? These are assumed initial conditions,',
       'not observed noon queues. The original empty-start results remain unchanged.','',
       'Design: 200 independent replications per policy in each of two conditions.',
       'Small initial group: 3 drive-thru orders and 2 walk-in orders at time zero.',
       'Larger initial group: 6 drive-thru orders and 4 walk-in orders at time zero.',
       'All initial orders enter their first service stage at time zero. Idle workers',
       'start serving immediately; excess orders wait. No order starts partway through',
       'payment or pickup. New arrivals continue at baseline rates for 60 minutes.',
       'All orders finish before termination. Service distributions and staffing policies',
       'are unchanged. Each condition uses matched inputs across staffing policies.','',
       'The estimand is mean remaining queue waiting after time zero for all modeled',
       'orders (initial orders plus new arrivals), averaged across replications.',
       'Unknown waiting before time zero is excluded. Channel means are combined with',
       'the original fixed weights 0.648 drive-thru / 0.352 walk-in.',
       'Utilization includes the full replication and drain. These stress tests do not',
       'reconstruct the restaurant at noon or estimate steady-state operation.','',
       'RESULTS: seconds, mean [pointwise 95% CI]','']
support=[]
for name,g in result.items():
    lines.append(name)
    lines.append('Policy   Drive-thru                 Walk-in                    Weighted')
    for p,s in g['summaries'].items():
        lines.append(f'{p:<9}{fmt(s[stats.WAIT[0]]):<27}{fmt(s[stats.WAIT[1]]):<27}{fmt(s[stats.WAIT[2]])}')
    lines+=['','Paired changes versus baseline; negative favors the alternative.',
            'Simultaneous 95% intervals adjust for all 30 comparisons within this condition.']
    for p in ['S1','S2','S3','S4']:
        c=next(c for c in g['comparisons'] if c['first']=='S0' and c['second']==p and c['metric']==stats.WAIT[2])['simultaneous_95_bonferroni']
        lines.append(f'{p} minus S0, weighted wait: {fmt(c)} seconds')
    counter_vs_exp=next(c for c in g['comparisons'] if c['first']=='S1' and c['second']=='S2' and c['metric']==stats.WAIT[2])['simultaneous_95_bonferroni']
    lines.append('S2 minus S1, weighted wait: '+fmt(counter_vs_exp)+' seconds')
    support.append(counter_vs_exp['low']>0)
    lines.append('')
if all(support):
    conclusion='The counter-cashier addition remains the stronger of the two tested one-person additions in both initial-order stress tests.'
else:
    conclusion='The relative benefit of the two one-person additions is not uniformly established across the initial-order stress tests; inspect the intervals above.'
lines+=['INTERPRETATION',conclusion,
        'The initial state affects waiting estimates, so report the empty-start assumption',
        'with the main results and cite these stress tests as a limited robustness check.',
        'Do not claim that this proves the correct initial state or removes all transient bias.','',
        'WHY NO WARM-UP DELETION?',
        'MS2 proposed a warm-up. The final study instead defines a finite 60-minute',
        'arrival window followed by drain. We retain all modeled orders because their',
        'waiting is part of that finite-period question. Warm-up deletion would answer',
        'a different question; it is not automatically appropriate for every simulation.',
        'The empty start is assessed with the two alternative initial-order conditions.',
        'A longer pre-lunch simulation or measured noon state would be stronger future work.','',
        'CHECKS',
        'All native reports completed; all admitted orders finished, all service counts',
        'and waiting totals reconcile, and counts and realized workloads match across',
        'policies in every replication. Counts also equal the corresponding empty-start',
        'arrival counts plus the specified initial orders in every replication.',
        'Each condition uses standard Create batch sizes',
        'at time zero; no unobserved customer records or pre-noon waiting are invented.',
        'Intervals cover Monte Carlo uncertainty conditional on model inputs. They do',
        'not include parameter estimation or structural uncertainty.','',
        'Reproduce with staffing_experiments.ps1 -Action Run -Group initial_small',
        'and -Group initial_large, followed by python scripts/analyze_initial_congestion.py.']
(OUT/'initial_congestion_findings.txt').write_text('\n'.join(lines)+'\n')
(OUT/'initial_congestion_results.json').write_text(json.dumps({'groups':groups,'results':result,'conclusion':conclusion},indent=2))
print('\n'.join(lines[:80]))

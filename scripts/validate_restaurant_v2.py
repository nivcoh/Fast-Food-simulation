"""Validate actual Arena outputs for both channels and limiting cases."""
from pathlib import Path
import json
import math
import re

ROOT = Path(__file__).resolve().parents[1] / 'restaurant_project/v2'
inputs = json.loads((ROOT/'service_inputs.json').read_text())


def reports(path, expected_reps):
    text = path.read_text(errors='replace')
    assert 'Simulation run complete.' in text, path
    sections = re.split(r'Summary for Replication \d+ of \d+', text)[1:]
    assert len(sections) == expected_reps, (path, len(sections))
    result = []
    for i, section in enumerate(sections, 1):
        section = re.split(r'Output Summary for \d+ Replications', section)[0]
        def fields(name):
            match = re.search(r'^' + re.escape(name) + r'\s+([^\r\n]+)', section, re.M)
            assert match, (path, i, name)
            return match[1].split()
        def number(name):
            return float(fields(name)[0])
        def count_tally(name):
            return int(fields(name)[-1])
        def tally_mean(name):
            f = fields(name)
            return None if f[0] == '--' else float(f[0])
        n_dt = int(number('DT Order Takers.NumberSeized'))
        n_walk = int(number('Counter Cashier.NumberSeized'))
        assert number('DT Cashier.NumberSeized') == number('DT Pickup Window.NumberSeized') == n_dt
        assert number('Shared Expediter.NumberSeized') == number('System.NumberOut') == n_dt+n_walk
        end_time = float(re.search(r'Replication ended at time\s*:\s*([\d.]+)', section)[1])
        assert end_time < 10000
        for entity, count in [('Drive Thru Customer',n_dt),('Walk In Customer',n_walk)]:
            for measure in ['VATime','WaitTime','TotalTime']:
                assert count_tally(f'{entity}.{measure}') == count
            assert float(fields(f'{entity}.WIP')[-1]) == 0
            if count:
                service = tally_mean(f'{entity}.VATime')
                wait = tally_mean(f'{entity}.WaitTime')
                total = tally_mean(f'{entity}.TotalTime')
                assert wait >= 0 and service > 0
                assert abs(total-service-wait) < .002, (path,i,entity,total,service,wait)
                if path.stem != 'FF_Check':
                    f = fields(f'{entity}.VATime')
                    assert float(f[-2]) > float(f[-3]) # service max > min
        for q,count in [('DT Order',n_dt),('DT Pay',n_dt),('DT Pickup',n_dt),('Walk Order And Pay',n_walk),('Walk Food Handoff',n_walk)]:
            assert count_tally(q+'.Queue.WaitingTime') == count
        row={'replication':i,'end_minutes':end_time,'drive_completed':n_dt,'walk_completed':n_walk,
             'drive_mean_wait_minutes':tally_mean('Drive Thru Customer.WaitTime'),
             'walk_mean_wait_minutes':tally_mean('Walk In Customer.WaitTime')}
        if path.stem == 'FF_Check':
            assert n_dt == n_walk == 3
            exact_service=sum(v['fitted_lognormal']['mean_seconds'] for v in inputs['stages'].values())/60
            assert abs(number('Drive Thru Customer.VATime')-exact_service) < .0002
            assert abs(number('Walk In Customer.VATime')-exact_service) < .0002
            # Simultaneous initial arrivals and deterministic draws make DT reach
            # the shared resource first; each walk-in waits one pickup duration.
            assert abs(number('Walk In Customer.WaitTime')-inputs['stages']['pickup']['fitted_lognormal']['mean_seconds']/60) < .0002
        else:
            assert end_time >= 60
        result.append(row)
    return result


all_runs = {}
for filename, reps in [('FF_V2',30),('checks/FF_Check',1),('checks/FF_NoWalk',3),('checks/FF_NoDrive',3)]:
    path=ROOT/(filename+'.out')
    rows=reports(path,reps)
    if filename.endswith('NoWalk'): assert all(r['walk_completed']==0 and r['drive_completed']>0 for r in rows)
    if filename.endswith('NoDrive'): assert all(r['drive_completed']==0 and r['walk_completed']>0 for r in rows)
    all_runs[filename]=rows
    check=json.loads((ROOT/(filename+'_runcheck.json')).read_text(encoding='utf-8-sig'))
    c=check['Counters']
    assert c['vInSystem']==0
    assert c['vAdmittedDT']==c['vCompletedDT']==rows[-1]['drive_completed']
    assert c['vAdmittedWalk']==c['vCompletedWalk']==rows[-1]['walk_completed']

record={
    'passed':True,
    'replications_checked':sum(len(r) for r in all_runs.values()),
    'checks':[
        'Grouped frequency lengths, nonnegative integer counts and multiple fit starts checked by extraction script',
        'Native Arena simulation completed for every variant',
        'Each customer traverses every required service station once',
        'Shared expediter service count equals both channel counts combined',
        'No customers remain and final admission/completion counters reconcile',
        'Service, waiting and total-time tallies have the expected customer counts',
        'Total time reconciles to service plus queue waiting within report rounding',
        'Service durations vary in stochastic variants',
        'Deterministic test has predictable shared-resource contention',
        'Each channel can operate with the other turned off',
        'No run hits the safety cap',
    ],
    'limits':'Implementation verification only. Does not establish empirical validity of walk-in proxies, staffing, tail extrapolation, initial state or omitted physical constraints.',
    'runs':all_runs,
}
(ROOT/'validation_v2.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
print(f'PASS: {record["replications_checked"]} actual Arena replications across 4 variants')
print('Main totals:',sum(r['drive_completed'] for r in all_runs['FF_V2']),'drive-thru;',sum(r['walk_completed'] for r in all_runs['FF_V2']),'walk-in')

from pathlib import Path
import json

root=Path(__file__).resolve().parents[1]
out=root/'restaurant_project/experiments'
out.mkdir(exist_ok=True,parents=True)
staff=[
    ('S0','Baseline',2,1,1,1),
    ('S1','Extra counter cashier',2,1,2,1),
    ('S2','Extra shared expediter',2,1,1,2),
    ('S3','Extra counter cashier and expediter',2,1,2,2),
    ('S4','Reallocate one order taker to counter',1,1,2,1),
]
policies=[]
for id,label,order,pay,counter,exp in staff:
    policies.append({'id':id,'label':label,'capacities':{'DT Order Takers':order,'DT Cashier':pay,'Counter Cashier':counter,'Shared Expediter':exp,'DT Pickup Window':1},'employees':order+pay+counter+exp})
groups=[{'id':'pilot','replications':3,'walk_rate_factor':1,'policies':['S0','S1']},
        {'id':'main','replications':500,'walk_rate_factor':1,'policies':[s[0] for s in staff]},
        {'id':'walk_low','replications':200,'walk_rate_factor':.5,'policies':['S0','S1','S4']},
        {'id':'walk_high','replications':200,'walk_rate_factor':1.5,'policies':['S0','S1','S4']}]
groups.extend([
    {'id':'initial_small','replications':200,'walk_rate_factor':1,'policies':[s[0] for s in staff], 'initial_orders':{'drive':3,'walk':2}},
    {'id':'initial_large','replications':200,'walk_rate_factor':1,'policies':[s[0] for s in staff], 'initial_orders':{'drive':6,'walk':4}},
])
for group in groups:
    total=42.768+23.232*group['walk_rate_factor']
    group['weights']={'drive':42.768/total,'walk':23.232*group['walk_rate_factor']/total}
plan={
    'question':'How do feasible staffing additions and a same-headcount reallocation change mean customer queue waiting and server occupancy?',
    'model_source':'restaurant_project/v2/FF_V2.doe',
    'policies':policies,'groups':groups,
    'replication_design':'60-minute admissions from empty, drain all admitted customers; utilization over full run including drain; no warm-up deletion.',
    'initial_condition_tests':'initial_small and initial_large add specified purchasing parties at time zero awaiting first service. Initial plus new orders are measured; pre-zero waiting excluded. These are hypothetical stress tests, not measured noon states. Each initial-condition group is a separate 30-comparison family.',
    'primary_metrics':['drive_mean_wait_minutes','walk_mean_wait_minutes','mix_weighted_mean_wait_minutes'],
    'weights':{'drive':.648,'walk':.352},
    'estimands':'Each replication contributes one channel mean wait and one time-average utilization per resource. Overall wait uses fixed assumed channel weights, not pooled customer rows.',
    'marginal_intervals':'Two-sided 95% Student t intervals across independent replications. Individual customer observations within a replication are not treated as independent.',
    'comparison_intervals':'Paired Student t intervals across matched replication numbers. For the main group, Bonferroni 95% simultaneous coverage across all 10 policy pairs x 3 waiting metrics = 30 comparisons.',
    'sensitivity_intervals':'Separate family within each sensitivity group: 3 policy pairs x 3 waiting metrics = 9 comparisons; not jointly adjusted across sensitivity groups.',
    'crn_design':'Separate streams for each channel arrival process and six channel-specific service inputs. Service samples are assigned on admission before queueing. Post-cutoff unused IAT samples use dummy streams 9/10 to preserve input-stream consumption across policies.',
    'seed_initialization':'Explicit initial seeds; Seeds Initialize No lets streams advance between replications. Each scenario starts from identical initial seeds. Pairing is checked using counts and realized service totals in every replication.',
    'initial_seeds':{'1':104729,'2':130363,'3':155921,'4':181081,'5':206369,'6':232003,'7':257053,'8':282089,'9':307243,'10':332623},
    'stream_map':{'1':'DT arrivals','2':'Walk arrivals','3':'DT order','4':'DT payment','5':'DT pickup','6':'Walk order proxy','7':'Walk payment proxy','8':'Walk handoff proxy'},
    'staffing_feasibility':['DT order-taker capacities never exceed the two modeled order positions.','Extra counter staffing assumes a second usable indoor counter position.','The physical drive-thru pickup window remains capacity one even with an extra expediter.','A physical window is not counted as an employee.','Service duration distributions are unchanged by staff additions.'],
    'limits':['Walk-in rate/service and staffing are assumptions.','Handoff occupancy includes possible food waiting, not measured active labor.','No detailed kitchen, lane blocking, initial lunch congestion or abandonment.','Monte Carlo intervals exclude uncertainty in estimated inputs and model structure.','Sensitivity is a limited robustness check, not a probability distribution for uncertain assumptions.'],
}
(out/'experiment_plan.json').write_text(json.dumps(plan,indent=2),encoding='utf-8')
print('Saved experiment plan before scenario execution')

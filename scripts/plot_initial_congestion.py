"""Export the finite-period initial-condition sensitivity figure."""
from pathlib import Path
import json, os
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'restaurant_project/submission_support'
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'tmp/matplotlib'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
initial=json.loads((OUT/'initial_congestion_results.json').read_text())['results']
main=json.loads((ROOT/'restaurant_project/experiments/staffing_results.json').read_text())['results']['main']
groups=[('Empty start\n500 replications',main),('3 DT + 2 walk-in initial orders\n200 replications',initial['initial_small']),('6 DT + 4 walk-in initial orders\n200 replications',initial['initial_large'])]
labels=['Baseline (5 staff)','+1 counter cashier (6)','+1 expediter (6)','+1 counter and expediter (7)','Reallocate to counter (5)']
colors=['#526274','#1769aa','#16837c','#7549a7','#b66718']
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
fig,axes=plt.subplots(1,3,figsize=(12,4.5),sharex=True,sharey=True)
fig.subplots_adjust(left=.25,right=.985,bottom=.28,top=.72,wspace=.15)
fig.suptitle('Staffing results with different initial queues',fontsize=16,weight='bold',y=.97)
maximum=0
for ax,(title,g) in zip(axes,groups):
    for i,(p,col) in enumerate(zip(['S0','S1','S2','S3','S4'],colors)):
        c=g['summaries'][p]['mix_weighted_mean_wait_minutes'];m=c['mean']*60
        ax.errorbar(m,i,xerr=[[60*(c['mean']-c['low'])],[60*(c['high']-c['mean'])]],fmt='o',color=col,capsize=3,markersize=6)
        maximum=max(maximum,c['high']*60)
    ax.set_title(title,fontsize=10,pad=14);ax.grid(axis='x',alpha=.22);ax.set_axisbelow(True)
    ax.set_xlabel('Weighted mean queue wait (seconds)',fontsize=9)
axes[0].set_yticks(range(5),labels);axes[0].invert_yaxis();axes[0].set_xlim(0,maximum*1.08)
fig.text(.015,.04,'Bars: pointwise 95% confidence intervals for mean replication outcomes. Weights: 64.8% drive-thru / 35.2% walk-in.\nInitial orders start at their first service stage; waiting before time zero is excluded. All modeled orders are included.\nThese are hypothetical initial-condition stress tests, not measured noon queues or steady-state estimates.',fontsize=9,color='#444444')
for ext in ['png','svg']:fig.savefig(OUT/f'initial_congestion.{ext}',dpi=220)
print('Created initial_congestion.png and initial_congestion.svg')

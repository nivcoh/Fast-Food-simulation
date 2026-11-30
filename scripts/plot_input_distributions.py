"""Plot original grouped observations against fitted bin probabilities."""
from pathlib import Path
import json, math, os
ROOT=Path(__file__).resolve().parents[1]
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'tmp/matplotlib'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

source=ROOT/'restaurant_project/v2/service_inputs.json'
d=json.loads(source.read_text())
out=ROOT/'restaurant_project/submission_support'
out.mkdir(exist_ok=True)
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False})
fig,axes=plt.subplots(1,3,figsize=(13,4.7))
fig.subplots_adjust(left=.055,right=.99,bottom=.25,top=.79,wspace=.29)
fig.suptitle('Drive-thru service inputs: observed groups and lognormal working fits',fontsize=15,weight='bold',y=.97)
lines=['INPUT DISTRIBUTIONS - GROUP 191','',
       'Source: FDOT 2024, Appendix B site 15, Palm Bay, printed p.64 / PDF p.72.',
       'Observed data are grouped frequencies, not individual service records.',
       'Bars show actual counts in 5-second intervals. The fitted line shows',
       'n times fitted probability in each interval, not density evaluated at its midpoint.',
       'The overflow bucket is annotated separately; it is not drawn as a 5-second bin.','']
for ax,(key,title) in zip(axes, [('order','Ordering'),('payment','Payment'),('pickup','Pickup')]):
    s=d['stages'][key];f=s['fitted_lognormal'];counts=s['frequency_5_second_bins_then_overflow'];n=sum(counts)
    mu=f['log_mu'];sigma=f['log_sigma']
    def cdf(x): return 0 if x<=0 else .5*(1+math.erf((math.log(x)-mu)/(sigma*math.sqrt(2))))
    expected=[n*(cdf(b+5)-cdf(b)) for b in range(0,195,5)]
    observed=counts[:-1]
    assert len(observed)==39 and n==f['n']
    ax.bar(range(0,195,5),observed,width=5,align='edge',color='#b6cadd',edgecolor='white',linewidth=.5,label='Observed count')
    ax.stairs(expected,range(0,200,5),color='#a23b22',linewidth=1.8,label='Fitted expected count')
    ax.set(xlim=(0,195),ylim=(0,max(max(observed),max(expected))*1.43),xlabel='Service time (seconds)',ylabel='Observations per 5-second interval',title=f'{title} (n = {n})')
    ax.set_xticks([0,30,60,90,120,150,180]);ax.grid(axis='y',alpha=.18);ax.set_axisbelow(True)
    tail=n*(1-cdf(195))
    ax.text(.98,.97,f'Overflow above 195 s\nObserved: {counts[-1]}; fitted: {tail:.2f}',ha='right',va='top',transform=ax.transAxes,fontsize=9)
    lines += [f'{title}: n={n}; fitted mean={f["mean_seconds"]:.2f} s; SD={f["sd_seconds"]:.2f} s.',
              f'Observed overflow count={counts[-1]}; fitted expected overflow count={tail:.3f}.']
axes[0].legend(loc='upper right',bbox_to_anchor=(1,.77),fontsize=8,frameon=False)
fig.text(.015,.025,'Source: FDOT 2024, Appendix B site 15, Palm Bay, printed p.64. Original 5-second groups; overflow shown separately.\nLognormal curves are working fits, not a formal goodness-of-fit acceptance. Payment overflow is treated as right-censored at 195 seconds.',fontsize=9,color='#444444')
for ext in ['png','svg']:fig.savefig(out/f'input_distributions.{ext}',dpi=220)
plt.close(fig)
lines += ['', 'Interpretation:',
          'All three inputs are nonnegative and right-skewed; a lognormal is a plausible',
          'working family. This comparison is descriptive and does not establish a unique',
          'distribution or formal goodness of fit. Ordering has a broad spread; payment',
          'and pickup are concentrated at shorter times with occasional long observations.',
          'Payment has one observation in the 195-3599.5 second overflow group.',
          'The fitted model expects substantially fewer than one such observation in this',
          'sample. Its extreme tail should therefore be treated as uncertain.',
          'Do not recreate individual records at bin midpoints or claim the exact overflow',
          'duration is known. The interval-likelihood fit uses the actual grouped counts.',
          'Arrival counts are available in only four 15-minute groups; the model assumes',
          'constant-rate independent Poisson streams, rather than claiming an interarrival',
          'goodness-of-fit test from unavailable timestamps. Walk-in services are proxies.',
          '', 'Reproduce: python scripts/plot_input_distributions.py (matplotlib required).']
(out/'input_distribution_notes.txt').write_text('\n'.join(lines)+'\n')
print('Created input_distributions.png, input_distributions.svg, input_distribution_notes.txt')

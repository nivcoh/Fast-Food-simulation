"""Fit grouped FDOT observations without manufacturing customer-level records.

Source: FDOT report PDF page 72 / printed page 64, Appendix B site 15,
1179 Malabar Rd, Palm Bay, weekday lunch. Frequencies visually checked
against the rendered page. The previous Table 5-3 site 11 alias is NOT assumed.
Only standard Python modules are required.
"""
from pathlib import Path
import hashlib
import json
import math
from statistics import NormalDist

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'restaurant_project' / 'v2'
OUT.mkdir(parents=True, exist_ok=True)
raw = json.loads((ROOT / 'references/data/palm_bay_baseline_extraction.json').read_text())


def normal_interval(a, b):
    # erfc avoids subtracting two CDFs close to one in the right tail.
    if a > 0:
        return 0.5 * (math.erfc(a / math.sqrt(2)) - math.erfc(b / math.sqrt(2)))
    return 0.5 * (math.erfc(-b / math.sqrt(2)) - math.erfc(-a / math.sqrt(2)))


def nelder_mead(fn, start):
    points = [list(start), [start[0] + .15, start[1]], [start[0], start[1] + .15]]
    for iteration in range(1200):
        points.sort(key=fn)
        values = [fn(p) for p in points]
        if max(abs(values[k] - values[0]) for k in (1, 2)) < 1e-10 and max(
            abs(points[k][j] - points[0][j]) for k in (1, 2) for j in (0, 1)
        ) < 1e-7:
            return points[0], values[0], iteration
        center = [(points[0][j] + points[1][j]) / 2 for j in (0, 1)]
        reflect = [2 * center[j] - points[2][j] for j in (0, 1)]
        if fn(reflect) < values[0]:
            expand = [center[j] + 2 * (reflect[j] - center[j]) for j in (0, 1)]
            points[2] = expand if fn(expand) < fn(reflect) else reflect
        elif fn(reflect) < values[1]:
            points[2] = reflect
        else:
            base = reflect if fn(reflect) < values[2] else points[2]
            contract = [(center[j] + base[j]) / 2 for j in (0, 1)]
            if fn(contract) < min(fn(reflect), values[2]):
                points[2] = contract
            else:
                points = [points[0]] + [[(p[j] + points[0][j]) / 2 for j in (0, 1)] for p in points[1:]]
    raise AssertionError('Grouped likelihood optimization did not converge')


def fit_grouped(counts, upper_last=math.inf):
    def objective(params):
        mu, log_sigma = params
        if not (0 < mu < 10 and -4 < log_sigma < 2):
            return 1e100
        sigma = math.exp(log_sigma)
        value = 0.0
        for i, n in enumerate(counts):
            if not n:
                continue
            lo = i * 5
            hi = (i + 1) * 5 if i < 39 else upper_last
            a = -math.inf if lo == 0 else (math.log(lo) - mu) / sigma
            b = math.inf if math.isinf(hi) else (math.log(hi) - mu) / sigma
            prob = normal_interval(a, b)
            if prob <= 0:
                return 1e100
            value -= n * math.log(prob)
        return value
    candidates = [nelder_mead(objective, [m, math.log(s)]) for m, s in [(3.4, .6), (4, 1), (3, 1.3)]]
    candidates.sort(key=lambda t: t[1])
    assert max(x[1] for x in candidates) - min(x[1] for x in candidates) < 1e-5
    (mu, log_sigma), loss, iterations = candidates[0]
    sigma = math.exp(log_sigma)
    mean = math.exp(mu + sigma * sigma / 2)
    sd = mean * math.sqrt(math.expm1(sigma * sigma))
    cdf_at_195 = NormalDist(mu, sigma).cdf(math.log(195))
    return {
        'n': sum(counts), 'log_mu': mu, 'log_sigma': sigma,
        'mean_seconds': mean, 'sd_seconds': sd, 'cv': sd / mean,
        'median_seconds': math.exp(mu),
        'p95_seconds': math.exp(mu + sigma * NormalDist().inv_cdf(.95)),
        'fitted_probability_above_195_seconds': 1 - cdf_at_195,
        'negative_log_likelihood_without_multinomial_constant': loss,
        'optimizer_iterations': iterations,
        'arena_expression_minutes': f'LOGN({mean/60:.12g},{sd/60:.12g})',
    }


stages = {}
for stage in ['order', 'payment', 'pickup']:
    counts = raw[stage + '_frequency']
    assert len(counts) == 40 and all(isinstance(n, int) and n >= 0 for n in counts)
    fitted = fit_grouped(counts)
    finite_n = sum(counts[:-1])
    finite_mid_mean = sum((i*5+2.5)*n for i, n in enumerate(counts[:-1])) / finite_n
    finite_mid_var = sum(n*((i*5+2.5)-finite_mid_mean)**2 for i,n in enumerate(counts[:-1])) / (finite_n-1)
    stages[stage] = {
        'frequency_5_second_bins_then_overflow': counts,
        'overflow_count': counts[-1],
        'finite_bin_midpoint_mean_seconds': finite_mid_mean,
        'finite_bin_midpoint_sample_sd_seconds': math.sqrt(finite_mid_var),
        'midpoint_note': 'Excludes overflow; exact raw moments are unavailable. Midpoints are only grouped-data approximations.',
        'fitted_lognormal': fitted,
    }
    if counts[-1]:
        # The printed last upper boundary is 59:59.5, likely an overflow bucket.
        # Record a finite-upper-bound check; do not use its midpoint as a duration.
        stages[stage]['finite_upper_3599_5_fit_check'] = fit_grouped(counts, 3599.5)

peak_inbound = sum(raw['inbound_vehicle_counts_15min'][4:])
assert peak_inbound == 66
drive_rate = peak_inbound * raw['drive_thru_share']
walk_rate = peak_inbound * (1-raw['drive_thru_share'])
result = {
    'source': {
        'title': 'Trip Generation Study for Coffee Shop with Drive-through and Fast-Food with Drive-through',
        'authors': ['Drew Roark', 'Bill Oliver'], 'year': 2024,
        'url': 'https://rosap.ntl.bts.gov/view/dot/79345/dot_79345_DS1.pdf',
        'pdf_sha256': hashlib.sha256((ROOT/'references/data/fdot_drive_through.pdf').read_bytes()).hexdigest(),
        'pdf_page': 72, 'printed_page': 64, 'appendix_site': 15,
        'address': raw['address'], 'service_observation_window': 'weekday lunch, 11:00-13:00',
        'arrival_baseline_window': '12:00-13:00',
        'site_alias_warning': 'No proven mapping to Table 5-3 site 11. Version 2 anchors all source references to this named appendix sheet.',
    },
    'extraction': {
        'method': 'Visual transcription of grouped frequencies, checked against the rendered PDF page',
        'bin_edges_seconds': list(range(0,200,5)) + [3599.5],
        'tail_treatment': 'Final 195-3599.5 second bucket modeled as right-censored at 195 seconds; finite-upper-bound sensitivity recorded for payment.',
        'counts_warning': 'Order and pickup have 80 observations; payment has 81. Treat as separate marginal samples; customer pairing/correlations cannot be reconstructed.',
        'fit_method': 'Zero-location lognormal maximum likelihood from interval probabilities, three numerical starts; no synthetic raw observations.',
        'fit_scope': 'Parametric working fit, consistent with the FDOT qualitative distribution discussion; not a certified goodness-of-fit result.',
    },
    'stages': stages,
    'traffic': {
        'inbound_vehicle_counts_15min_1100_to_1300': raw['inbound_vehicle_counts_15min'],
        'drive_thru_fraction': raw['drive_thru_share'],
        'peak_hour_inbound_vehicles': peak_inbound,
        'drive_rate_per_hour': drive_rate, 'walk_rate_per_hour': walk_rate,
        'derivation': '66 inbound vehicles/hour times 0.648 or 0.352; assumes share applies to the selected hour.',
        'walk_in_limitation': 'Parking vehicles are not measured walk-in orders. One non-drive-thru vehicle = one purchasing party is a scenario assumption. Foot traffic, party size and mobile pickup are not observed.',
    },
    'assumptions': [
        'One entity is one purchasing party/order, not one individual diner.',
        'Independent homogeneous Poisson arrival streams over a 60-minute window; constant rates are approximations to the 15-minute counts.',
        'Both channels start empty. No warm-up is deleted. This is an assumed finite-window experiment, not a reconstructed initial lunch queue.',
        'Sample ordering, payment and pickup independently because joint timestamps are unavailable.',
        'Walk-in counter service = independent order draw plus payment draw using drive-thru distributions as proxies.',
        'Walk-in food handoff uses pickup distribution as a proxy. No extra full kitchen delay is added.',
        'Two dedicated drive-thru order takers; one drive-thru cashier; one walk-in counter cashier; one shared expediter for both handoff locations are assumed staffing assignments.',
        'A drive-thru pickup seizes both the physical pickup window (capacity 1) and the shared expediter; walk-in handoff seizes the shared expediter only.',
        'Pickup dwell can include food waiting. Expediter utilization measures assumed occupied/committed time, not observed hands-on labor.',
        'FIFO, shared order-position queue, unlimited intermediate storage, no physical no-passing/blocking, no balking or reneging, no seated dining or explicit food-production subsystem.',
        'Admit only before minute 60 and drain all admitted orders. Report full-replication utilization including drain.',
    ],
}
(OUT/'service_inputs.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print('Written',OUT/'service_inputs.json')
for stage, s in stages.items():
    f=s['fitted_lognormal']
    print(f'{stage}: n={f["n"]}, mean={f["mean_seconds"]:.4f}s, sd={f["sd_seconds"]:.4f}s, CV={f["cv"]:.4f}; {f["arena_expression_minutes"]}')
print('Derived rates per hour:',drive_rate,walk_rate)

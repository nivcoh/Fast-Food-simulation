# Fast-food restaurant simulation — compact team package

Group 191, ISYE 6644, Topic 4. This package contains the current working models,
data, completed analyses, figures and reproducibility scripts. It is not the finished MS3 submission.

## Open these first

1. `restaurant_project/v2/FF_V2.doe`: current baseline with drive-thru and walk-in customers.
2. `restaurant_project/v2/README_V2.txt`: data, assumptions, model logic and verification.
3. `restaurant_project/experiments/staffing_findings.txt`: staffing conclusions and confidence intervals.
4. `restaurant_project/submission_support/initial_congestion_findings.txt`: initial-queue robustness check.

## Native Arena models included

Open with installed Arena 16.20 on Windows.

| File | Purpose |
| --- | --- |
| `restaurant_project/v2/FF_V2.doe` | Editable current baseline; 30 replications |
| `restaurant_project/experiments/main/S0.doe` | Experimental baseline; 500 replications |
| `restaurant_project/experiments/main/S1.doe` | Add one counter cashier; 500 replications |
| `restaurant_project/experiments/main/S2.doe` | Add one shared expediter; 500 replications |
| `restaurant_project/experiments/main/S3.doe` | Add both; 500 replications |
| `restaurant_project/experiments/main/S4.doe` | Reallocate one order taker to the counter; 500 replications |
| `restaurant_project/v2/checks/FF_Check.doe` | Deterministic implementation check |
| `restaurant_project/v2/checks/FF_NoDrive.doe` | Walk-in-only implementation check |
| `restaurant_project/v2/checks/FF_NoWalk.doe` | Drive-thru-only implementation check |

The sensitivity scenario models are omitted to avoid duplicating the same model structure.
Their completed native `.out` reports, replication-level results, plans and construction
script are included. The saved evidence covers 5,700 final experiment replications:
2,500 main, 1,200 walk-in demand, and 2,000 initial-order stress-test replications.

## Other relevant files

- `service_inputs.json` in `v2/`: full grouped counts, fitted parameters, source metadata and assumptions.
- `references/data/palm_bay_baseline_extraction.json`: original grouped-data transcription.
- `references/data/fdot_source_page_72.png`: the actual input-data source page.
- `experiments/staffing_results.json`: original main and walk-in-demand replication results and intervals.
- `submission_support/initial_congestion_results.json`: initial-order replication results and intervals.
- `.png` and `.svg` figures in `experiments/` and `submission_support/`: report-ready input, waiting, utilization and robustness figures.
- `.out` files: actual native Arena evidence; retained because the checking/analysis scripts read them.
- `scripts/`: construction, experiments, fitting, checks, analysis and figure exports.
- `reports/project MS2 - group 191.pdf`: the earlier progress report, not a final report.
- `FILE_MANIFEST.json`: hashes and file inventory for this compact set.

## Source report omitted from this ZIP

The complete FDOT PDF is available at:
[Roark and Oliver (2024), FDOT drive-through study](https://rosap.ntl.bts.gov/view/dot/79345/dot_79345_DS1.pdf).
Inputs use Appendix B site 15, Palm Bay, printed page 64 / PDF page 72. The relevant
page and transcription are included here. Download the full report into
`references/data/fdot_drive_through.pdf` before rerunning `extract_fdot_variability.py`;
the script hashes that PDF as part of its provenance record. The full PDF is not
needed to open Arena models or recompute confidence intervals from saved outputs.
The original PDF SHA-256 is recorded in `service_inputs.json`.

## Recompute results

Run from this folder's root, with Python 3.9 or newer:

```text
python scripts/validate_restaurant_v2.py
python scripts/analyze_staffing.py
python scripts/analyze_initial_congestion.py
```

These use the standard library and saved `.out` reports. To export figures, install
`requirements.txt` and run `plot_input_distributions.py`, `export_staffing_findings.py`
and `plot_initial_congestion.py` from `scripts/`.

To recreate an omitted sensitivity model in installed Arena, run
`scripts/staffing_experiments.ps1 -Action Run -Group walk_low` (or `walk_high`,
`initial_small`, `initial_large`). This reruns that group's scenarios and replaces its
saved `.out` reports: use a separate working copy to preserve the supplied evidence.
Pilot models and reports are intentionally excluded.

## What is still unfinished

The final-report PDF and final review of the running Arena animation remain pending.
The models retain their existing animated queues and entity pictures. Read the
documented proxy, staffing, starting-state and utilization assumptions before drawing
operational conclusions. Implementation checks do not establish empirical validity.

## Uploading and submitting

Extract this ZIP before uploading the project contents to GitHub so individual models
and documents are accessible. Keep the relative folder structure. The GitHub repository
is a collaboration tool; the course requests the final report PDF separately from the
ZIP of essential model/code/data and README files. This compact ZIP is a working set,
not a declaration that all final-submission requirements have been completed.

Omitted: full FDOT PDF, instructor guidance PDFs/Word document, older models, duplicate
sensitivity models, installers, example projects, temporary outputs, databases and backups.
Those reference documents remain in the original local workspace/full handoff package.

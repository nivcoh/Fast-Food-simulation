GROUP 191 - FAST FOOD RESTAURANT, VERSION 2
Updated 28 November 2026

MAIN FILE
Open FF_V2.doe in Arena 16.20. Earlier DT_Lunch.doe and DT_Verify.doe in the
parent directory are preserved as version 1. The new model has both drive-thru
and walk-in customers, variable service times, and a shared food expediter.

EVIDENCE AND THE SOURCE CHANGE
Roark, D., and Oliver, B. (2024), Trip Generation Study for Coffee Shop with
Drive-through and Fast-Food with Drive-through. Florida DOT, Agreement BEF47.
https://rosap.ntl.bts.gov/view/dot/79345/dot_79345_DS1.pdf

Version 2 is anchored to Appendix B, printed page 64 / PDF page 72:
  Site 15, McDonald's, 1179 Malabar Rd, Palm Bay, FL 32907, weekday lunch.
  Sheet labeled 7/30/2024; that is a sheet date, not a verified field-work date.
  Observed ordering/payment/pickup protocol; 2 ordering lanes into 1 pickup lane.

Version 1 used Table 5-3 Site 11's summary means. The report's site numbering
differs between sections, and the alias has not been proven. We therefore do
not attach the appendix histogram to that summary row. Version 2 uses the
named appendix sheet as its source. Its fitted means are consequently slightly
different from the version 1 constants. This is a deliberate source change.

SERVICE VARIABILITY EXTRACTED
The sheet contains grouped frequencies in 5-second intervals from 0-5 through
190-195 seconds, then a final 195-3599.5 second bucket. These are marginal
histograms, not customer-level timestamp records. We visually checked the
transcription against the source page. The counts are:
  Ordering: 80 observations; payment: 81; pickup: 80.
The unequal counts are retained; no observation is silently deleted or added.
They cannot be paired to reconstruct correlations between service stages.

Working grouped-data lognormal fits (all moments below in SECONDS):
  Stage       n     Fitted mean     Fitted standard deviation     CV
  Ordering   80       59.6644                39.0583              0.6546
  Payment    81       33.0651                24.8713              0.7522
  Pickup     80       22.6809                21.2546              0.9371

Method: zero-location lognormal maximum likelihood using each interval's
probability mass, rather than generating pretend raw observations at bin
midpoints. Three numerical starting points converged to the same solution.
The FDOT discussion on printed pages 26-28 supports lognormal as a candidate
family. No formal goodness-of-fit acceptance or distribution uniqueness is
claimed. These fitted means/SDs are model estimates, not reported raw moments.

The last payment bucket contains ONE observation. Its exact duration is unknown.
For fitting, we treat that bucket as right-censored at 195 seconds. We also
record a check using the printed upper boundary 3599.5 seconds. The payment
tail therefore remains an important modeling uncertainty. We never substitute
the midpoint of that nearly one-hour-wide bin as an observed service duration.
The ordering and pickup overflow counts are zero.

Arena LOGN takes the arithmetic mean and standard deviation of the lognormal
variable, NOT the mean/SD of its logarithm. The installed official Getting
Started with Arena manual, printed pages 177-178, confirms this convention.
Native delay units are MINUTES. The baseline expressions are:
  Order:  LOGN(0.994406594781,0.650971011463)
  Pay:    LOGN(0.551085546297,0.414521114055)
  Pickup: LOGN(0.378014392077,0.354243176089)
The model uses equivalent editable vorderMean/vorderSD, vpaymentMean/vpaymentSD,
and vpickupMean/vpickupSD variables in those expressions.

service_inputs.json contains the full transcription, fitted log parameters,
arithmetic moments, source-page metadata, source-PDF SHA256, and assumptions.
It is the source-of-truth input record for this version. To reproduce the
calculation, run scripts/extract_fdot_variability.py from the workspace.

ARRIVALS: OBSERVATIONS VERSUS ASSUMPTIONS
The source gives inbound VEHICLE counts of 14, 22, 13, and 17 in the four
15-minute intervals beginning 12:00, 12:15, 12:30, and 12:45 (66 inbound total).
It gives a drive-thru share of 64.8% for the sheet. Applying that share to the
selected hour yields the following derived baseline rates:
  Drive-thru: 66 x 0.648 = 42.768 purchasing parties/hour.
  Walk-in:   66 x 0.352 = 23.232 purchasing parties/hour.

IMPORTANT WALK-IN ASSUMPTIONS:
1. We assume the reported share applies to the selected 12:00-13:00 hour.
2. One vehicle that parks is assumed to correspond to one walk-in purchasing
   party/order. Parking vehicles are not direct measurements of walk-in orders.
   Staff vehicles, delivery/mobile pickup, pedestrians and party size are not
   separately identified. Do not call 23.232/hour an observed walk-in rate.
3. Independent Poisson arrival streams with constant rates are assumed. The
   four observed 15-minute counts are retained in service_inputs.json, but the
   model uses the one-hour average, rather than a fitted nonstationary process.
4. One entity represents one purchasing party/order, not each person dining.
5. Service histograms cover 11:00-13:00; their use for the selected hour assumes
   a common service distribution across that lunch observation window.

SERVICE AND STAFFING ASSUMPTIONS
Drive-thru path:
  DT Order -> DT Pay -> DT Pickup -> Depart.
Walk-in path:
  Walk Order And Pay -> Walk Food Handoff -> Depart.

Walk-in counter service is the sum of independent ordering and payment draws
from the drive-thru fits, multiplied by vWalkCounterScale (default 1).
Walk-in handoff uses the pickup fit times vWalkHandoffScale (default 1).
These are cross-channel service proxies, not measured walk-in distributions.
There is no additional explicit kitchen delay: pickup dwell may already contain
waiting for food, so adding a full preparation delay would risk double-counting.

Resources and assumed baseline capacities:
  DT Order Takers      2 dedicated employees, one per ordering position
  DT Cashier           1 dedicated drive-thru payment employee
  Counter Cashier      1 dedicated indoor order/payment employee
  Shared Expediter     1 employee committed to either channel's food handoff
  DT Pickup Window     1 physical window (not an additional employee)

The observed two-to-one lane layout is source-backed. Employee assignments,
including the separate payment employee and shared expediter, are assumptions.
DT Pickup requests BOTH the physical pickup window and shared expediter in
one Seize operation; walk-in handoff requests the shared expediter only. This
creates a documented interaction between customer channels. An extra expediter
would not create an extra physical pickup window.

Utilization means occupied/committed time under these assumptions. Pickup dwell
includes possible food waiting, so expediter utilization is NOT a measurement
of hands-on food-handling labor. An explicit kitchen or detailed active-labor
model would require additional data and a different service decomposition.

RUN DESIGN AND OTHER SIMPLIFICATIONS
- Main model: 30 replications, empty initial system, no discarded warm-up.
  Empty initial lunch conditions are assumed, not reconstructed from the field.
- Accept arrivals only while TNOW < vCloseMinute, default 60 minutes.
- Drain both channels until vInSystem is zero; a separate closing-clock event
  triggers the cutoff even if the system happens to be empty.
- 10000 minutes is a safety cap, not the study duration.
- FIFO queues, pooled ordering queue, unlimited intermediate storage.
- No lane blocking/no-passing constraints, travel delays, seating, balking,
  reneging, menu categories, mobile ordering, or detailed food production.
- Ordering, payment and pickup draws are independent; dependence is unknown.
- Utilization averages over the full replication INCLUDING the drain period.
  It is not utilization restricted to the 60-minute arrival window.
- Simulated confidence intervals are conditional on these inputs/assumptions.
  They do not include input-fit uncertainty or walk-in proxy uncertainty.

HOW TO RUN AND CHANGE INPUTS
Open FF_V2.doe, use Run > Check Model, then Run > Go. Use End Simulation before
editing after a run. Animated queues, vehicle/person entity pictures, and
separate diagram rows identify the two channels.

Edit the Variable data module for:
  vDriveRate, vWalkRate: orders/hour (zero disables that arrival stream).
  vCloseMinute: admission cutoff in minutes.
  vorderMean/vorderSD, vpaymentMean/vpaymentSD, vpickupMean/vpickupSD: minutes.
  vWalkCounterScale/vWalkHandoffScale: assumed proxy multipliers.
Edit the Resource data module for employee or physical-position capacities.
Changing staffing does not automatically change the delay distributions.
Save scenario copies before editing the baseline.

Keep both admission and completion count assignments when adding new paths.
vAdmittedDT/vCompletedDT and vAdmittedWalk/vCompletedWalk are explicit counters.
At termination each admitted count must equal its completed count, and
vInSystem must equal zero. Because a scheduled post-cutoff arrival may be
discarded, the entity type's raw NumberIn/NumberOut can include excluded tokens.
Use completion counters, service counts, or completed-customer tally sample
sizes for admitted throughput; System.NumberOut counts admitted completions.

CHECKS AND FILES
checks/FF_Check.doe: deterministic, 3 admitted orders per channel. Tests routing,
  time conversion and shared handoff contention with predictable durations.
checks/FF_NoWalk.doe: zero walk-in demand, 3 replications.
checks/FF_NoDrive.doe: zero drive-thru demand, 3 replications.
validation_v2.json: implementation checks across the saved Arena reports.
FF_V2_runcheck.json: end-of-run counters for the final main replication.
*.out: actual Arena text reports; Arena also generates .db/.p/.dsn/report files.

These tests establish implementation consistency, not real-world validation.
Staffing experiments are now complete in ../experiments/: 500 replications for
each of five policies, plus 200 replications for each of three policies at both
half and 1.5 times baseline walk-in demand (3,700 final replications total).
See ../experiments/staffing_findings.txt for conclusions, confidence intervals,
assumptions and reproduction instructions; staffing_results.json contains the
replication-level results. Native main policy models are main/S0.doe to S4.doe
under ../experiments/. FF_V2.doe remains the original v2 baseline.
Remaining research could test service-proxy multipliers,
payment-tail sensitivity and initial congestion.
The uncertainty in those assumptions should be visible in the final report.

REPRODUCIBILITY AND COURSE DISCLOSURE
Workspace scripts/extract_fdot_variability.py reproduces the extraction/fits.
Workspace scripts/build_restaurant_v2.ps1 builds and runs each native variant.
Existing .doe output names are protected from accidental overwriting.
Record ChatGPT/Codex assistance with transcription, fitting, model construction,
automation scripting and verification in the course's required AI disclosure.

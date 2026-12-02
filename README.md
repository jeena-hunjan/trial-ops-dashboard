# Clinical Trial Operations Dashboard

Data downloaded from ClinicalTrials.gov on 27 November 2026.

An interactive dashboard on 1,594 real diabetes and obesity trials from ClinicalTrials.gov. It shows how trials perform operationally (timelines, enrolment, sites and early stopping), with an honest, exploratory model of which trials are likely to stop early.

**Live app:** https://trial-ops-dashboard.streamlit.app/


## Why I built it

Delays and early terminations are among the most expensive problems in clinical research. I wanted to see what public registry data can tell a trial manager or feasibility analyst: how long trials take, why they stop, and whether the warning signs are visible at the design stage.

## What it shows

| Page | What it answers |
|---|---|
| **Portfolio overview** | How many trials, what share were terminated, median duration, trials by start year, and termination by phase and sponsor type. |
| **Recruitment and timelines** | Duration by status, enrolment by status, whether more sites means longer trials, reasons for stopping, and the countries hosting the most sites. |
| **Early-termination risk** | An exploratory model that estimates a design's chance of termination, with a frank account of how well it performs. |

Sidebar filters (phase, sponsor type, start year) apply to the first two pages. Every chart has a **Show the SQL** box with the query behind it.

## Data

- **Source:** [ClinicalTrials.gov API v2](https://clinicaltrials.gov/data-api/api), downloaded on 27 November 2026 with a re-runnable Python script.
- **Inclusion criteria:** interventional; Phase 2, Phase 2/3 or Phase 3; conditions matching diabetes or obesity; started 1 January 2010 to 31 December 2019; final status Completed or Terminated.
- **Why stop at 2019:** if recent trials were included, only the short ones and those stopped early would have finished, which would make recent years look worse than they are.
- **Counts:** the API returned 2,021 trials. Cleaning removed 184 that were not strictly Phase 2–3 (for example Phase 1/2) and 243 that were off-topic, leaving **1,594 trials** (153 terminated, 9.6%). Together they have 55,971 sites in 85 countries and 562 lead sponsors.
- **Cleaning rules:**
  - **Phase:** standardised to Phase 2, Phase 2/3 or Phase 3.
  - **Month-only dates:** dates such as `2014-03` (889 start dates) set to the first of the month and flagged.
  - **Sponsor type:** the registry's sponsor class grouped into *Industry*, *Government* (NIH, other federal and government bodies) and *Academic/other* (universities, hospitals and others).
  - **Off-topic trials removed:** a trial is kept only if at least one condition is core to diabetes or obesity. This removes, for example, diabetic retinopathy, diabetic foot ulcers and diabetes insipidus.

### Database design

A SQLite database (`data/trials.db`, about 5 MB) with four related tables, plus two views built on top (`trial_summary` and `stop_reasons`):


| Table | One row per | Rows |
|---|---|---|
| `trials` | trial (status, phase, dates, enrolment, design) | 1,594 |
| `sponsors` | lead sponsor (name, class, type) | 562 |
| `sites` | trial site (facility, city, country) | 55,971 |
| `conditions` | trial–condition pair | 2,491 |

## SQL analysis

| # | Question | Finding |
|---|---|---|
| 1 | [Trials by phase, status and start year](sql/q01_counts_by_phase_status_year.sql) | Trial starts fell from 222 in 2010 to 104 in 2019. |
| 2 | [Termination rate overall](sql/q02a_overall_termination_rate.sql) and [by phase and sponsor type](sql/q02_termination_by_phase_sponsor.sql) | 153 of 1,594 trials (9.6%) were terminated. The large groups range from 6% to 11%; higher rates such as Government Phase 2 (19.2%) rest on only 26 trials. |
| 3 | [Median duration by phase](sql/q03_median_duration_by_phase.sql) | Phase 2: 18.1 months; Phase 3: 21.5; Phase 2/3: 26.9. |
| 4 | [Enrolment, completed vs terminated](sql/q04_enrolment_completed_vs_terminated.sql) | The average is misleading (terminated 451 vs completed 393) because of a few very large trials. The medians are 49 vs 130, and 77 of 153 terminated trials enrolled fewer than 50 people. 21 finished trials still report an *estimated* enrolment. |
| 5 | [Sites and duration, by phase](sql/q05_sites_countries_duration.sql) | Single-site trials ran longest: a median of 23.0 months in Phase 2 and 27.0 in Phase 3, against about 15–23 months for multi-site trials. |
| 6 | [Reasons for stopping](sql/q06_reasons_for_stopping.sql) (categories built in [this view](sql/q06a_stop_reasons_view.sql)) | Recruitment problems (24.8%) and business or strategic decisions (20.3%) were the most common. Safety was 11.1% and efficacy or futility 6.5%. |
| 7 | [Countries hosting the most sites](sql/q07_top_countries.sql) | The United States has 21,427 sites across 775 trials, then Japan (3,242) and Canada (2,262). |
| 8 | [Termination trend by start year](sql/q08_termination_trend_by_year.sql) | The rate stays between 5.6% and 11.2% each year, except 2018 at 21.1% (27 of 128 trials). |

The queries use joins, CTEs and window functions. SQLite has no `MEDIAN` function, so queries 3 and 5 calculate medians with `ROW_NUMBER()`. Query 8 uses `LAG()` and a running total.

## Key findings

- **Most early stops are operational, not scientific.** Recruitment and business reasons account for 69 of the 153 terminations, against 27 for safety or efficacy.
- **Terminated trials enrolled far fewer people:** a median of 49 against 130 for completed trials. Part of this is *because* they stopped, which is why enrolment is excluded from the model.
- **Single-site trials run longest** within each phase. This is consistent with slower recruitment at a single centre.
- **2018 was an outlier:** 21.1% of trials started that year were terminated, around double the usual rate.
- **Design features predict termination only weakly** (see the model section below).

## Model: can trial design predict early termination?

**Question:** using only information known when a trial starts, can we estimate the chance it will be terminated rather than completed?

**Inputs (known at the start):**
- phase
- sponsor type
- allocation (randomised or not)
- masking (blinding)
- intervention model
- primary purpose
- number of arms
- whether there is a data monitoring committee

**Excluded to prevent leakage**, meaning information that is only known at the end, or the answer itself:
- **Enrolment:** for finished trials this is the *actual* number, which depends on how the trial went.
- **Completion dates and duration:** only known at the end.
- **The reason for stopping:** only exists for stopped trials.
- **Trial and sponsor identifiers:** the model would memorise sponsors rather than learn patterns.
- **Site and country counts:** the registry keeps only the final list of sites, and a trial stopped early may never have opened all of them. These are tested in a separate comparison model only.

**Method:**
- **Split by date, not at random:** trained on trials started 2010–2016 (1,211 trials, 101 terminated) and tested once on trials started 2017–2019 (383 trials, 52 terminated). This mimics real use: learn from the past, predict the future.
- **Model:** logistic regression in a scikit-learn pipeline.
- **Settings:** regularisation chosen by 5-fold cross-validation on the training set only.
- **Tree-based model:** a gradient-boosting model was also tried. It wasn't better on cross-validation (AUROC 0.634 vs 0.642), so the simpler, more explainable model was kept.

**Results on the test set (2017–2019, 52 terminated trials):**

| Model | Test AUROC (95% CI) | Average precision | Brier score |
|---|---|---|---|
| Baseline A: no skill (same risk for everyone) | 0.500 | 0.136 | 0.1201 |
| Baseline B: sponsor type only | 0.491 (0.415–0.563) | 0.135 | 0.1203 |
| **Main model** | **0.576 (0.495–0.648)** | 0.154 | 0.1203 |
| Comparison: main model + site counts | 0.535 (0.452–0.614) | 0.152 | 0.1228 |

AUROC measures how well the model ranks terminated trials above completed ones: 0.5 is chance and 1.0 is perfect. The 95% CI is a bootstrap interval from 1,000 resamples. Average precision should be compared with the test prevalence of 13.6%. For the Brier score, lower is better.

**What this means:**
- **The main model is only slightly better than chance.** It scores 0.576, and its confidence interval includes 0.5, so the test set can't confirm it beats guessing. Its probabilities are no more accurate than the no-skill baseline (Brier 0.1203 vs 0.1201).
- **The score fell between training and testing,** from 0.642 in cross-validation to 0.576 on the later trials. The later years looked different from the earlier ones.
- **Site counts helped in training but not on the test set** (cross-validation 0.669, test 0.535). This is consistent with the concern that final site counts partly reflect the outcome rather than predict it.
- **Calibration:** predicted risks were too low in four of the five risk groups, because the termination rate rose from 8.3% in the training years to 13.6% in the test years.
- **Associations:** among features backed by at least 30 training trials, trials where allocation is "not applicable", which are single-group designs (odds ratio 7.56), were associated with higher odds of termination. Phase 3 (0.46) and crossover designs (0.42) were associated with lower odds. These are associations, not causes.

This is a realistic result: the main recorded reasons for stopping (recruitment and business decisions) aren't visible in a trial's design. Operational data such as site activation dates and enrolment over time would be needed to do better.

## Limitations

- **Self-reported data:** public registry records, self-reported by sponsors, so fields can be missing or inconsistent.
- **Latest record only:** only the latest version of each record is available, so planned enrolment and the original site list are lost, and some fields are final values, not start values.
- **Start years 2010–2019:** restricted to avoid including only fast-finishing recent trials.
- **Excluded statuses:** 91 Withdrawn trials (stopped before enrolling anyone) and 244 Unknown-status trials (record never updated) are excluded, which changes the termination rate.
- **Off-topic trials:** 243 were removed by a keyword rule on conditions, which may not be perfect.
- **Stop reasons:** grouped by keyword matching on free text, so some trials may be misclassified.
- **Small test set:** only 52 terminated trials, so the AUROC confidence interval is wide and includes 0.5.
- **Changing termination rate:** higher in the test years (13.6%) than in training (8.3%), so predicted risks are too low overall.
- **Site counts:** site and country counts are left out of the main model because they come from the final record.
- **One therapeutic area:** diabetes and obesity only, so results may not apply elsewhere.
- **Associations only:** not causes.

## How to run it locally

Requires Python 3.12. In PowerShell on Windows:

```powershell
git clone https://github.com/jeena-hunjan/trial-ops-dashboard.git
cd trial-ops-dashboard
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

python -m src.fetch_trials      # download raw data from the API (optional: the database is included)
python -m src.build_database    # clean the data and rebuild data/trials.db
python -m src.train_model       # train and evaluate the model
python -m src.check_data        # 10 automated data and model checks
streamlit run app.py
```

The repository already includes the database and trained model, so `streamlit run app.py` works straight after installing. Re-downloading gives today's registry snapshot, so counts may differ from those above.

## Tech stack

Python 3.12, requests, pandas, SQLite, scikit-learn, Streamlit and Altair; deployed on Streamlit Community Cloud.

## Disclaimer

This is an exploratory analysis of public data. It is not a clinical or operational decision tool. Not affiliated with ClinicalTrials.gov or any sponsor.

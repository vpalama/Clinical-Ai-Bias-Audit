# Clinical AI Bias Audit — Research Prototype

A Streamlit dashboard that shows how a clinical AI prediction score performs across
demographic groups. **Synthetic data only — not for clinical decisions.** This is a
research proof of concept: not a diagnosis system, not a validated fairness assessment,
and it makes no HIPAA, FDA or other regulatory compliance claim.

## Setup (macOS / Linux / Windows)

    python3 -m venv .venv
    source .venv/bin/activate          # Windows: .venv\Scripts\activate
    python -m pip install -r requirements.txt

## Run

    python -m streamlit run app.py

Open http://localhost:8501. The bundled `data/simulated_patients.csv` loads automatically;
upload another CSV with the same columns on the Data Overview tab.

## Test

    python -m pytest

## The three tabs

1. **Data Overview** — upload, record/column counts, per-category counts, real validation
   results, exclusion counts by reason (plus the unique excluded total), dataset preview.
2. **Bias Audit** — choose comparison (artificial group, sex, age bands) and threshold, press
   **Run audit**. Shows KPIs, three fairness gaps, three charts, subgroup table and findings.
   If you change a setting after running, results are hidden and "Audit needs updating" is shown.
3. **Audit Report** — summary of the latest completed audit with dataset SHA-256 fingerprint
   and a downloadable PDF. PDF export is disabled whenever the audit is stale.

## Rules the code follows

- Predicted positive when `score >= threshold` (threshold rounded to 2 decimals).
- A metric with a zero denominator is shown as **Not estimable** (never 0%).
- A gap is **Not estimable** if any group's required metric is; groups are never dropped.
- Gaps are percentage points (pp): demographic parity = max − min selection rate; equal
  opportunity = max − min sensitivity; equalized odds = larger of sensitivity gap and
  false-positive-rate gap.
- Records are excluded only from the comparison they affect (e.g. missing age does not
  exclude a record from a sex comparison). The original data is never modified.
- Ages are valid from 0 to 120. Age bands are `[start, next start)` with a visible `<first`
  band; boundaries are editable and are printed in the PDF.
- Group A / Group B are artificial categories, never ethnicity labels.

## Project layout

    app.py                    entry point
    config.py                 constants, design tokens, fixed text
    modules/                  loading, validation, eligibility, metrics, fairness,
                              findings, audit engine, charts, PDF (no Streamlit code)
    components/               sidebar, theme CSS, session state, the three tabs
    tests/                    pytest suite (validation, metrics, fairness, engine, PDF, UI)

"""Tab 2: Bias Audit."""
from __future__ import annotations

import pandas as pd
import streamlit as st

import config
from components import state
from components.styles import card_title, page_title, section_title, warn_banner
from modules.audit_engine import AuditResult, run_audit
from modules.formatting import fmt_int, fmt_pct, fmt_pp, fmt_threshold
from modules.metrics import METRIC_LABELS
from modules.preprocessing import describe_age_bands
from modules.visualizations import CHART_METRICS, metric_chart


def _subgroup_table(result: AuditResult) -> pd.DataFrame:
    rows = []
    for g in result.groups:
        m = g.metrics
        rows.append({
            "Group": g.display_name, "N": fmt_int(m.n),
            "Actual positives": fmt_int(m.positives), "Actual negatives": fmt_int(m.negatives),
            "Accuracy": fmt_pct(m.accuracy), "Sensitivity": fmt_pct(m.sensitivity),
            "Specificity": fmt_pct(m.specificity), "False-positive rate": fmt_pct(m.fpr),
            "False-negative rate": fmt_pct(m.fnr), "Selection rate": fmt_pct(m.selection_rate),
        })
    return pd.DataFrame(rows).set_index("Group")


def fairness_cards(result: AuditResult) -> None:
    """Three gap cards plus any 'not estimable' explanations (also used on the report tab)."""
    fr = result.fairness
    cols = st.columns(3)
    for col, gap, help_text in (
        (cols[0], fr.demographic_parity, "Highest minus lowest group selection rate."),
        (cols[1], fr.equal_opportunity, "Highest minus lowest group sensitivity."),
        (cols[2], fr.equalized_odds, "Larger of the sensitivity gap and the false-positive-rate gap."),
    ):
        col.metric(gap.name, fmt_pp(gap.value), help=help_text)
    st.caption(
        "pp = percentage points. Equalized odds components: sensitivity gap "
        f"{fmt_pp(fr.equal_opportunity.value)}, false-positive-rate gap {fmt_pp(fr.fpr_gap.value)}."
    )
    for gap in (fr.demographic_parity, fr.equal_opportunity, fr.fpr_gap, fr.equalized_odds):
        if gap.value is None and gap.reason:
            st.info(f"**{gap.name}: not estimable.** {gap.reason}")


def _show_results(result: AuditResult) -> None:
    o = result.overall

    # Overall KPIs
    k = st.columns(4)
    k[0].metric("Records analyzed", fmt_int(o.n))
    k[1].metric("Accuracy", fmt_pct(o.accuracy))
    k[2].metric("Sensitivity", fmt_pct(o.sensitivity))
    k[3].metric("Specificity", fmt_pct(o.specificity))
    k = st.columns(4)
    k[0].metric("Precision", fmt_pct(o.precision))
    k[1].metric("F1 score", fmt_pct(o.f1))
    k[2].metric("Selection rate", fmt_pct(o.selection_rate))
    k[3].metric("Records excluded", fmt_int(result.n_excluded))
    for name, reason in o.reasons.items():
        st.caption(f"{METRIC_LABELS[name]}: not estimable \u2014 {reason}")

    section_title("Fairness gaps")
    fairness_cards(result)

    section_title("Group comparison")
    cols = st.columns(3)
    for col, (metric, title) in zip(cols, CHART_METRICS.items()):
        with col, st.container(border=True):
            card_title(title)
            st.plotly_chart(
                metric_chart(result.groups, metric), width="stretch",
                config={"displayModeBar": False}, key=f"chart_{metric}",
            )

    section_title("Subgroup performance")
    st.table(_subgroup_table(result))
    st.caption("N is the number of records used for that group's calculations (eligible records only).")
    na = [
        f"{g.display_name} \u2014 {METRIC_LABELS[name]}: {reason}"
        for g in result.groups for name, reason in g.metrics.reasons.items()
    ]
    if na:
        with st.expander("Why are some values not estimable?"):
            for line in na:
                st.markdown(f"- {line}")
    for line in result.small_group_flags:
        st.caption(f"\u26a0\ufe0f {line}")
    with st.expander("Records used and excluded"):
        st.write(
            f"{fmt_int(result.n_eligible)} of {fmt_int(result.n_loaded)} loaded records were analysed; "
            f"{fmt_int(result.n_excluded)} were excluded (unique)."
        )
        st.table(pd.DataFrame(
            [(k, fmt_int(v)) for k, v in result.reason_counts.items()], columns=["Reason", "Records"]
        ).set_index("Reason"))

    with st.container(border=True):
        card_title("Audit interpretation")
        for line in result.findings:
            st.write(line)
    warn_banner(config.REVIEW_WARNING)

    st.button(
        "View Audit Report", type="primary", key="go_report",
        on_click=state.go_to_tab, args=(config.TAB_REPORT,),
    )


def render() -> None:
    page_title("Bias Audit")
    ds, val = st.session_state.dataset, st.session_state.validation
    if ds is None or val is None:
        st.info("Load a dataset on the Data Overview tab first.")
        return
    if not val.can_audit:
        st.error("The audit cannot run. " + " ".join(i.message for i in val.errors))
        return

    # --- A. Controls ---------------------------------------------------------------
    c1, c2, c3 = st.columns([1.3, 1.7, 0.8], vertical_alignment="bottom")
    c1.selectbox("Compare by", list(config.COMPARISONS), key="ctl_comparison")
    c2.slider(
        "Prediction threshold", 0.0, 1.0, step=config.THRESHOLD_STEP, format="%.2f", key="ctl_threshold",
        help="Predicted positive if score \u2265 threshold.",
    )
    run = c3.button("Run audit", type="primary", width="stretch", key="run_audit")

    is_age = config.COMPARISONS[st.session_state.ctl_comparison] == "age"
    with st.expander("Age band boundaries (used when comparing by age)", expanded=is_age):
        st.text_input(
            "Lower bound of each band, comma-separated", key="age_starts_text",
            help="Bands are [start, next start). A band below the first boundary is always included.",
        )
        starts, err = state.current_age_starts()
        if err:
            st.error(err)
        else:
            st.caption(" \u2022 ".join(describe_age_bands(starts)))

    if run:
        settings = state.current_settings()
        if settings is None:
            st.error("Fix the age band boundaries before running the audit.")
        else:
            with st.spinner("Running audit\u2026"):
                st.session_state.audit_result = run_audit(ds, val, settings)
                st.session_state.pdf_cache = None

    # --- Status-dependent display ------------------------------------------------------
    status = state.status()
    result: AuditResult | None = st.session_state.audit_result
    if status == "none":
        st.info("No audit has been run yet. Choose a comparison and threshold, then click **Run audit**.")
    elif status == "invalid":
        st.warning("**Audit needs updating.** The age band boundaries are invalid, so the previous results are hidden.")
    elif status == "stale":
        last = result.settings
        st.warning(
            "**Audit needs updating.** The comparison or threshold changed since the last audit "
            f"(last audit: {last.comparison_label}, threshold {fmt_threshold(last.threshold)}). "
            "Click **Run audit** to recalculate. Earlier results are hidden and PDF export is disabled until then."
        )
    else:
        st.caption(
            f"Audit completed with: {result.settings.comparison_label}, "
            f"threshold {fmt_threshold(result.settings.threshold)} \u2014 {result.analysed_at}"
        )
        _show_results(result)

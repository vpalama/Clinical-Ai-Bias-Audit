"""Tab 1: Data Overview."""
from __future__ import annotations

import pandas as pd
import streamlit as st

import config
from components import state
from components.styles import card_title, note, page_title
from modules.formatting import fmt_int
from modules.preprocessing import build_eligibility, describe_age_bands, display_category

_ICONS = {"success": "\u2705", "warning": "\u26a0\ufe0f", "error": "\u274c", "info": "\u2139\ufe0f"}


def _counts_table(elig, key: str) -> pd.DataFrame:
    rows = [(display_category(key, c), fmt_int(n)) for c, n in elig.loaded_counts.items()]
    rows.append(("Missing / invalid", fmt_int(elig.n_missing_category)))
    return pd.DataFrame(rows, columns=["Category", "Records"]).set_index("Category")


def render() -> None:
    page_title("Data Overview")

    # --- A. Upload -----------------------------------------------------------
    with st.container(border=True):
        card_title("Load your synthetic dataset")
        uploaded = st.file_uploader(
            "Upload CSV", type=["csv"], key="uploader", label_visibility="collapsed"
        )
        state.sync_dataset(uploaded)
        ds = st.session_state.dataset
        val = st.session_state.validation
        if ds is not None:
            origin = "bundled sample" if ds.source == "sample" else "uploaded file"
            st.markdown(f"\U0001F4C4 **{ds.filename}** \u2022 {origin}")
            st.caption(f"SHA-256: `{ds.sha256}`")
        note("Upload a CSV with the columns: " + ", ".join(config.PREVIEW_COLUMNS) + " (patient_id and severity are optional).")

    if st.session_state.load_error:
        st.error(f"Could not load the dataset: {st.session_state.load_error}")
    if ds is None or val is None:
        st.info("No dataset loaded yet. Upload a CSV file above to begin.")
        return

    # --- B. Summary cards --------------------------------------------------------
    c1, c2, c3 = st.columns(3)
    c1.metric("Records", fmt_int(ds.n_rows))
    c2.metric("Columns", fmt_int(ds.n_cols))
    c3.metric("Data type", config.DATASET_TYPE_LABEL)

    if not val.can_audit:
        st.error(
            "The audit is blocked until the dataset is corrected. "
            + " ".join(i.message for i in val.errors)
        )

    # --- C and D. Comparisons and data checks ------------------------------------
    left, right = st.columns(2)
    with left, st.container(border=True):
        card_title("Available comparisons")
        label = st.selectbox("Show record counts for", list(config.COMPARISONS), key="ov_comparison")
        key = config.COMPARISONS[label]
        starts, _ = state.current_age_starts()
        starts = starts or config.DEFAULT_AGE_BAND_STARTS
        elig = build_eligibility(ds.df, val.flags, key, starts)
        st.table(_counts_table(elig, key))
        if key == "age":
            st.caption("Age bands (change them on the Bias Audit tab): " + " \u2022 ".join(describe_age_bands(starts)))
        if key == "group":
            st.caption(config.ARTIFICIAL_GROUP_NOTE)

    with right, st.container(border=True):
        card_title("Data checks")
        for issue in val.issues:
            icon = _ICONS.get(issue.level, "")
            st.markdown(
                f'<div class="check-line"><span class="check-icon">{icon}</span>'
                f'<span class="check-text">{issue.message}</span></div>',
                unsafe_allow_html=True,
            )
        note("Checks run automatically when a file is loaded.")
        with st.expander("Column types"):
            st.table(pd.DataFrame({"Column": list(val.dtypes), "Type": list(val.dtypes.values())}).set_index("Column"))

    # --- E. Exclusion policy -------------------------------------------------------
    with st.container(border=True):
        card_title(f"Records eligible for the {label.lower()} comparison")
        m1, m2, m3 = st.columns(3)
        m1.metric("Records loaded", fmt_int(elig.n_loaded))
        m2.metric("Eligible for analysis", fmt_int(elig.n_eligible))
        m3.metric("Excluded (unique records)", fmt_int(elig.n_excluded))
        reasons = pd.DataFrame(
            [(k, fmt_int(v)) for k, v in elig.reason_counts.items()], columns=["Exclusion reason", "Records"]
        ).set_index("Exclusion reason")
        st.table(reasons)
        st.caption(
            "A record is used for performance metrics only if it has a valid label and score, plus a valid "
            "value for the attribute being compared. Problems with other attributes never exclude it. "
            "Reason counts can overlap (one record can have several problems), so they may add up to more "
            "than the unique excluded total. Nothing is removed from the original data."
        )

    # --- F. Preview ---------------------------------------------------------------
    with st.container(border=True):
        card_title("Dataset preview")
        cols = [c for c in config.PREVIEW_COLUMNS if c in ds.df.columns]
        colcfg = {}
        for c, fmt in (("score", "%.3f"), ("severity", "%.2f")):
            if c in cols and pd.api.types.is_numeric_dtype(ds.df[c]):
                colcfg[c] = st.column_config.NumberColumn(format=fmt)
        st.dataframe(ds.df[cols], hide_index=True, height=300, width="stretch", column_config=colcfg)
    st.markdown(f"\u2139\ufe0f *{config.ARTIFICIAL_GROUP_NOTE}*")

    st.button(
        "Continue to Bias Audit \u2192", type="primary", key="go_audit",
        on_click=state.go_to_tab, args=(config.TAB_AUDIT,),
    )

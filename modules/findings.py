"""Dynamic, neutral findings text generated from the actual audit results."""
from __future__ import annotations

import config
from modules.fairness import FairnessResult, GapResult
from modules.formatting import fmt_int, fmt_pct, fmt_pp, fmt_threshold
from modules.metrics import Metrics


def _lower_pct(value: float | None) -> str:
    text = fmt_pct(value)
    return text.lower() if value is None else text


def _gap_sentence(gap: GapResult, noun: str) -> str:
    if gap.value is None:
        return f"The {gap.name.lower()} is not estimable. {gap.reason}"
    return (
        f"The {gap.name.lower()} is {fmt_pp(gap.value)}: {noun} is highest for "
        f"{gap.high_group} ({fmt_pct(gap.high_value)}) and lowest for "
        f"{gap.low_group} ({fmt_pct(gap.low_value)})."
    )


def small_group_flags(groups: list) -> list[str]:
    """Display-only cautions for small groups (never changes a calculation)."""
    out = []
    for g in groups:
        m: Metrics = g.metrics
        problems = []
        if m.n < config.MIN_GROUP_N:
            problems.append(f"only {m.n} records")
        if m.n and m.positives < config.MIN_CLASS_N:
            problems.append(f"only {m.positives} actual positives")
        if m.n and m.negatives < config.MIN_CLASS_N:
            problems.append(f"only {m.negatives} actual negatives")
        if problems:
            out.append(f"{g.display_name}: {', '.join(problems)}; estimates may be unstable.")
    return out


def build_findings(
    *,
    comparison_label: str,
    threshold: float,
    n_loaded: int,
    n_eligible: int,
    n_excluded: int,
    reason_counts: dict[str, int],
    overall: Metrics,
    groups: list,
    fairness: FairnessResult,
) -> list[str]:
    """Return findings as a list of short paragraphs."""
    t = fmt_threshold(threshold)
    names = ", ".join(g.display_name for g in groups) or "none"
    out: list[str] = []

    out.append(
        f"Records were classed as predicted positive when score \u2265 {t}. "
        f"{fmt_int(n_eligible)} of {fmt_int(n_loaded)} loaded records were eligible for the "
        f"{comparison_label.lower()} comparison across {len(groups)} categories ({names})."
    )
    out.append(
        f"Across all analysed records, accuracy was {_lower_pct(overall.accuracy)}, "
        f"sensitivity {_lower_pct(overall.sensitivity)} and specificity "
        f"{_lower_pct(overall.specificity)}."
    )

    if fairness.n_groups < 2:
        out.append(
            "A between-group comparison needs at least two categories, so all fairness gaps "
            "are not estimable for this selection."
        )
    else:
        out.append(_gap_sentence(fairness.equal_opportunity, "sensitivity"))
        out.append(_gap_sentence(fairness.fpr_gap, "the false-positive rate"))
        eodds = fairness.equalized_odds
        if eodds.value is None:
            out.append(f"The equalized odds gap is not estimable. {eodds.reason}")
        else:
            driver = fairness.equalized_odds_driver
            why = (
                "the sensitivity and false-positive-rate gaps are equal"
                if driver == "tie"
                else f"it is set by the {driver}"
            )
            out.append(f"The equalized odds gap is {fmt_pp(eodds.value)}; {why}.")
        out.append(_gap_sentence(fairness.demographic_parity, "the selection rate"))

        # Prevalence context (only if groups differ noticeably)
        prev = {
            g.display_name: g.metrics.positives / g.metrics.n
            for g in groups
            if g.metrics.n > 0
        }
        if len(prev) >= 2 and (max(prev.values()) - min(prev.values())) >= 0.05:
            parts = ", ".join(f"{k} {fmt_pct(v)}" for k, v in prev.items())
            out.append(
                f"Actual-positive prevalence differs between groups ({parts}), which can "
                "influence selection rates independently of model behaviour."
            )

    if n_excluded:
        top = sorted(((k, v) for k, v in reason_counts.items() if v), key=lambda kv: -kv[1])[:3]
        detail = "; ".join(f"{k}: {fmt_int(v)}" for k, v in top)
        out.append(
            f"{fmt_int(n_excluded)} loaded records were excluded from this comparison "
            f"({detail}). Reasons can overlap."
        )
    else:
        out.append("No loaded records were excluded from this comparison.")

    flags = small_group_flags(groups)
    if flags:
        out.append("Caution \u2014 " + " ".join(flags))

    out.append(
        "Observed differences warrant further review and do not alone establish bias. "
        "These results come from synthetic data and are not clinical evidence."
    )
    return out

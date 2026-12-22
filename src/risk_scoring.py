"""Transparent 1-100 risk scoring, Low/Medium/High bands and threshold tuning."""

from __future__ import annotations

import re
from dataclasses import replace

import pandas as pd

from config.settings import DETECTION_CONFIG, RISK_CONFIG, DetectionConfig
from src.suspicious_detection import detect_suspicious_activity

REVIEW_STATUS = "Pending Review (Not Confirmed Fraud)"
ALERT_REPORT_COLUMNS = ["transaction_id", "account_id", "transaction_date", "transaction_time",
                        "transaction_amount", "detection_rule", "rule_name", "reason",
                        "risk_score", "risk_category", "investigation_status"]
CONFLUENCE_BONUS = 6          # per extra rule on one transaction
ACCOUNT_RULE_BONUS = 8        # per extra distinct rule on one account
ACCOUNT_REPEAT_BONUS = 2      # per extra flagged transaction
ACCOUNT_REPEAT_BONUS_CAP = 15


def risk_band(score: float) -> str:
    if score <= RISK_CONFIG.low_max:
        return "LOW RISK"
    if score <= RISK_CONFIG.medium_max:
        return "MEDIUM RISK"
    return "HIGH RISK"


def rule_score(rule: str, amount: float = 0.0, account_status: str = "", reason: str = "") -> int:
    """Base weight from config plus the documented severity add-on."""
    score = RISK_CONFIG.rule_weights[rule]
    if rule == "R01":
        score += 14 if amount >= 300_000 else 7 if amount >= 200_000 else 0
    elif rule == "R06" and account_status == "Blocked":
        score += 20
    elif rule == "R07":
        ratio = re.search(r"is ([\d.]+)x", reason)
        if ratio and float(ratio.group(1)) >= 10:
            score += 10
    return min(score, RISK_CONFIG.high_max)


def score_alerts(alerts: pd.DataFrame) -> pd.DataFrame:
    """Add score, band and review status to each rule-level alert."""
    out = alerts.copy()
    out["risk_score"] = [
        rule_score(r.detection_rule, r.transaction_amount, r.account_status, r.reason)
        for r in out.itertuples()
    ]
    out["risk_category"] = out["risk_score"].map(risk_band)
    out["investigation_status"] = REVIEW_STATUS
    return out[ALERT_REPORT_COLUMNS]


def consolidate_transactions(scored: pd.DataFrame) -> pd.DataFrame:
    """One row per flagged transaction, so KPI totals never double-count."""
    columns = ["transaction_id", "account_id", "transaction_date", "transaction_time",
               "transaction_amount", "triggered_rules", "rule_count", "risk_score",
               "risk_category", "reasons", "investigation_status"]
    rows = []
    for tid, g in scored.sort_values("detection_rule").groupby("transaction_id", sort=False):
        g = g.drop_duplicates("detection_rule")
        first = g.iloc[0]
        score = min(int(g["risk_score"].sum()) + CONFLUENCE_BONUS * (len(g) - 1), RISK_CONFIG.high_max)
        rows.append((tid, first["account_id"], first["transaction_date"], first["transaction_time"],
                     first["transaction_amount"], ", ".join(g["detection_rule"]), len(g), score,
                     risk_band(score),
                     " | ".join(f"[{r}] {why}" for r, why in zip(g["detection_rule"], g["reason"])),
                     REVIEW_STATUS))
    out = pd.DataFrame(rows, columns=columns)
    return out.sort_values(["risk_score", "rule_count", "transaction_id"],
                           ascending=[False, False, True]).reset_index(drop=True)


def summarise_accounts(classified: pd.DataFrame, accounts: pd.DataFrame) -> pd.DataFrame:
    """Account score = worst transaction + bonus for varied rules and repeat activity."""
    columns = ["account_id", "flagged_transaction_count", "total_flagged_amount_inr",
               "distinct_rules_triggered", "max_txn_risk_score", "avg_txn_risk_score",
               "account_risk_score", "risk_category", "triggered_rules"]
    rows = []
    for account_id, g in classified.groupby("account_id"):
        rules = sorted({r for value in g["triggered_rules"] for r in value.split(", ")})
        worst = int(g["risk_score"].max())
        score = min(worst + ACCOUNT_RULE_BONUS * (len(rules) - 1)
                    + min(ACCOUNT_REPEAT_BONUS * (len(g) - 1), ACCOUNT_REPEAT_BONUS_CAP),
                    RISK_CONFIG.high_max)
        rows.append((account_id, len(g), round(float(g["transaction_amount"].abs().sum()), 2), len(rules),
                     worst, round(float(g["risk_score"].mean()), 1), score, risk_band(score),
                     ", ".join(rules)))
    out = pd.DataFrame(rows, columns=columns)
    meta = accounts.drop_duplicates("account_id")[
        ["account_id", "customer_id", "branch_name", "account_type", "account_status"]]
    out = out.merge(meta, on="account_id", how="left")
    return out.sort_values(["account_risk_score", "flagged_transaction_count", "account_id"],
                           ascending=[False, False, True]).reset_index(drop=True)


def evaluate_threshold_tuning(
    txns: pd.DataFrame,
    accounts: pd.DataFrame,
    thresholds: list[float] | None = None,
    cfg: DetectionConfig = DETECTION_CONFIG,
) -> pd.DataFrame:
    """Incident 07: how many transactions R01 flags at each amount threshold."""
    rows = []
    for limit in thresholds or [25_000, 50_000, 100_000, 150_000, 250_000]:
        hits = detect_suspicious_activity(
            txns, accounts, replace(cfg, high_value_threshold=float(limit)), rules=["R01"])
        pct = round(len(hits) / max(len(txns), 1) * 100, 3)
        assessment = ("Too noisy (high false positives)" if pct > 5
                      else "Balanced investigative load")
        rows.append((int(limit), len(hits), pct, hits["account_id"].nunique(), assessment))
    return pd.DataFrame(rows, columns=["r01_threshold_inr", "flagged_count", "flagged_pct_of_txns",
                                       "unique_accounts", "assessment"])

"""Suspicious activity detection rules R01-R07.

Each rule takes the prepared transactions and returns a list of (row_index, reason).
Thresholds come from config.settings.DetectionConfig. An alert is NOT confirmed fraud.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from config.settings import DETECTION_CONFIG, INDIAN_CITY_COORDS, DetectionConfig

RULE_NAMES = {
    "R01": "High-Value Transaction",
    "R02": "Rapid Consecutive Transactions",
    "R03": "High Daily Transaction Frequency",
    "R04": "Distant Geographical Locations",
    "R05": "Repeated Failed Then Successful",
    "R06": "Inactive or Blocked Account Activity",
    "R07": "Unusually High Debit Activity",
}
ALERT_COLUMNS = ["transaction_id", "account_id", "transaction_date", "transaction_time",
                 "transaction_amount", "detection_rule", "rule_name", "reason", "account_status"]


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two points in kilometres."""
    la1, lo1, la2, lo2 = np.radians([lat1, lon1, lat2, lon2])
    h = np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2
    return float(6371.0 * 2 * np.arcsin(np.sqrt(h)))


def prepare(txns: pd.DataFrame) -> pd.DataFrame:
    """Normalise types and sort each account's transactions in time order."""
    df = txns.copy()
    df["transaction_amount"] = pd.to_numeric(df["transaction_amount"], errors="coerce")
    df["transaction_date"] = pd.to_datetime(df["transaction_date"]).dt.strftime("%Y-%m-%d")
    df["ts"] = pd.to_datetime(df["transaction_date"] + " " + df["transaction_time"].astype(str))
    return df.sort_values(["account_id", "ts", "transaction_id"]).reset_index(drop=True)


def rule_r01_high_value(df: pd.DataFrame, cfg: DetectionConfig = DETECTION_CONFIG) -> list:
    limit = cfg.high_value_threshold
    hits = df[df["transaction_amount"] > limit]
    return [(i, f"Amount INR {amt:,.2f} exceeds high-value threshold of INR {limit:,.2f}")
            for i, amt in hits["transaction_amount"].items()]


def rule_r02_rapid(df: pd.DataFrame, cfg: DetectionConfig = DETECTION_CONFIG) -> list:
    """Flag every transaction that belongs to a burst of N or more inside the window."""
    window = pd.Timedelta(minutes=cfg.rapid_window_minutes).to_timedelta64()
    n = cfg.rapid_min_count
    found: dict[int, str] = {}
    for _, g in df.groupby("account_id", sort=False):
        ts, idx = g["ts"].to_numpy(), g.index.to_numpy()
        for start in range(len(ts)):
            end = int(np.searchsorted(ts, ts[start] + window, "right"))
            if end - start >= n:
                minutes = (ts[end - 1] - ts[start]) / np.timedelta64(1, "m")
                reason = (f"{end - start} transactions from same account within {minutes:.1f} min "
                          f"(limit: <{n} per {cfg.rapid_window_minutes} min)")
                for i in idx[start:end]:
                    found.setdefault(int(i), reason)
    return list(found.items())


def rule_r03_daily_frequency(df: pd.DataFrame, cfg: DetectionConfig = DETECTION_CONFIG) -> list:
    limit = cfg.high_daily_txn_threshold
    out = []
    for (_, day), g in df.groupby(["account_id", "transaction_date"], sort=False):
        if len(g) > limit:
            reason = f"Account performed {len(g)} transactions on {day} (threshold: {limit}/day)"
            out += [(i, reason) for i in g.index]
    return out


def _coordinates(row) -> tuple[float, float] | None:
    """Coordinates for a transaction, or None when the location cannot be evaluated."""
    city = INDIAN_CITY_COORDS.get(str(row.transaction_location))
    return (city[0], city[1]) if city else None


def rule_r04_distant_locations(df: pd.DataFrame, cfg: DetectionConfig = DETECTION_CONFIG) -> list:
    """Compare consecutive mapped locations. Unmapped cities are skipped, never guessed."""
    out, previous = [], {}
    for row in df.itertuples():
        point = _coordinates(row)
        if point is None:
            continue
        if row.account_id in previous:
            prev_row, prev_point = previous[row.account_id]
            minutes = (row.ts - prev_row.ts).total_seconds() / 60
            if minutes <= cfg.distant_location_window_minutes:
                km = haversine_km(*prev_point, *point)
                if km >= cfg.distant_location_km:
                    out.append((row.Index, (
                        f"Travel anomaly: {prev_row.transaction_location} -> {row.transaction_location} "
                        f"({km:.0f} km in {minutes:.0f} min; prev txn {prev_row.transaction_id})")))
        previous[row.account_id] = (row, point)
    return out


def rule_r05_failed_then_success(df: pd.DataFrame, cfg: DetectionConfig = DETECTION_CONFIG) -> list:
    """A success that follows N or more consecutive failures inside the time window."""
    window = pd.Timedelta(hours=cfg.failed_before_success_window_hours)
    out = []
    for _, g in df.groupby("account_id", sort=False):
        failures: list = []
        for row in g.itertuples():
            if row.transaction_status == "Failed":
                failures.append(row.ts)
            elif row.transaction_status == "Success":
                recent = [t for t in failures if row.ts - t <= window]
                if len(recent) >= cfg.failed_before_success_count:
                    out.append((row.Index, f"{len(recent)} failed transactions followed by Success "
                                           f"within {cfg.failed_before_success_window_hours}h"))
                failures = []
    return out


def rule_r06_inactive_blocked(df: pd.DataFrame, cfg: DetectionConfig = DETECTION_CONFIG) -> list:
    hits = df[df["account_status"].isin(["Inactive", "Blocked"])]
    return [(r.Index, f"Transaction attempted/posted on {r.account_status} account ({r.account_id})")
            for r in hits.itertuples()]


def rule_r07_unusual_debit(df: pd.DataFrame, cfg: DetectionConfig = DETECTION_CONFIG) -> list:
    """Compare each debit with the account's usual behaviour.

    Ratio: against the average of the account's OTHER debits (leave-one-out).
    Z-score: distance from that average, in standard deviations of ALL its debits.
    Limitation: the spike is part of that deviation, so accounts with very few
    debits (about 10 or fewer) cannot reach a z-score of 3.
    """
    out = []
    debits = df[(df["transaction_type"] == "Debit") & (df["transaction_amount"] > 0)]
    for _, g in debits.groupby("account_id", sort=False):
        values, idx = g["transaction_amount"].to_numpy(float), g.index.to_numpy()
        n = len(values)
        if n - 1 < cfg.high_debit_min_history:
            continue
        total, std = values.sum(), values.std(ddof=1)
        if std == 0:
            continue
        for pos, amount in enumerate(values):
            mean = (total - amount) / (n - 1)
            z, ratio = (amount - mean) / std, amount / mean
            if (amount >= cfg.high_debit_min_amount and z >= cfg.high_debit_zscore
                    and ratio >= cfg.high_debit_min_multiplier):
                out.append((int(idx[pos]), (
                    f"Debit INR {amount:,.2f} is {ratio:.1f}x account avg INR {mean:,.2f} "
                    f"(z-score: {z:.2f}, n={n})")))
    return out


RULES = {
    "R01": rule_r01_high_value,
    "R02": rule_r02_rapid,
    "R03": rule_r03_daily_frequency,
    "R04": rule_r04_distant_locations,
    "R05": rule_r05_failed_then_success,
    "R06": rule_r06_inactive_blocked,
    "R07": rule_r07_unusual_debit,
}


def detect_suspicious_activity(
    txns: pd.DataFrame,
    accounts: pd.DataFrame,
    cfg: DetectionConfig = DETECTION_CONFIG,
    rules: list[str] | None = None,
) -> pd.DataFrame:
    """Run the rules and return one row per (transaction, rule)."""
    df = prepare(txns)
    status = accounts.drop_duplicates("account_id").set_index("account_id")["account_status"]
    df["account_status"] = df["account_id"].map(status)
    frames = []
    for rule in rules or list(RULES):
        hits = RULES[rule](df, cfg)
        if not hits:
            continue
        part = df.loc[[i for i, _ in hits]].copy()
        part["detection_rule"], part["rule_name"] = rule, RULE_NAMES[rule]
        part["reason"] = [reason for _, reason in hits]
        frames.append(part[ALERT_COLUMNS])
    if not frames:
        return pd.DataFrame(columns=ALERT_COLUMNS)
    return pd.concat(frames, ignore_index=True)

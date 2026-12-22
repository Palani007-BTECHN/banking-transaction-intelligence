"""Central configuration for the Banking Transaction Intelligence System."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


@dataclass(frozen=True)
class PathConfig:
    root: Path = PROJECT_ROOT
    data_dir: Path = PROJECT_ROOT / "data"
    raw_dir: Path = PROJECT_ROOT / "data" / "raw"
    processed_dir: Path = PROJECT_ROOT / "data" / "processed"
    rejected_dir: Path = PROJECT_ROOT / "data" / "rejected"
    sample_data_dir: Path = PROJECT_ROOT / "data" / "sample_data"
    checkpoints_dir: Path = PROJECT_ROOT / "data" / "checkpoints"
    reports_dir: Path = PROJECT_ROOT / "reports"
    sql_results_dir: Path = PROJECT_ROOT / "reports" / "sql_investigation_results"
    sql_dir: Path = PROJECT_ROOT / "sql"
    logs_dir: Path = PROJECT_ROOT / "logs"
    screenshots_dir: Path = PROJECT_ROOT / "screenshots"
    output_dir: Path = PROJECT_ROOT / "output"
    exports_dir: Path = PROJECT_ROOT / "output" / "exports"
    offline_db_path: Path = PROJECT_ROOT / "data" / "processed" / "banking_offline_demo.db"

    def ensure_dirs(self) -> None:
        for path in [
            self.raw_dir,
            self.processed_dir,
            self.rejected_dir,
            self.sample_data_dir,
            self.checkpoints_dir,
            self.reports_dir,
            self.sql_results_dir,
            self.sql_dir,
            self.logs_dir,
            self.screenshots_dir,
            self.output_dir,
            self.exports_dir,
        ]:
            path.mkdir(parents=True, exist_ok=True)


@dataclass(frozen=True)
class DatabaseConfig:
    mode: str = os.getenv("DB_MODE", "auto").strip().lower()  # auto | mysql | offline
    host: str = os.getenv("MYSQL_HOST", "localhost")
    port: int = int(os.getenv("MYSQL_PORT", "3306"))
    user: str = os.getenv("MYSQL_USER", "root")
    password: str = os.getenv("MYSQL_PASSWORD", "")
    database: str = os.getenv("MYSQL_DATABASE", "Banking_Transaction_System")

    @property
    def is_mysql_configured(self) -> bool:
        return bool(self.host and self.user and self.password and self.password != "your_mysql_password_here")


@dataclass(frozen=True)
class DetectionConfig:
    # R01: High-value transaction threshold (INR)
    high_value_threshold: float = float(os.getenv("HIGH_VALUE_THRESHOLD_INR", "100000"))
    # R02: Rapid consecutive transactions window (minutes)
    rapid_window_minutes: int = int(os.getenv("RAPID_TXN_WINDOW_MINUTES", "10"))
    rapid_min_count: int = 3  # >=3 txns within 10 mins (or pair within 10 mins flagged as rapid burst)
    # R03: High daily transaction frequency
    high_daily_txn_threshold: int = int(os.getenv("HIGH_DAILY_TXN_THRESHOLD", "10"))
    # R04: Distant location transactions
    distant_location_km: float = float(os.getenv("DISTANT_LOCATION_KM_THRESHOLD", "500"))
    distant_location_window_minutes: int = int(os.getenv("DISTANT_LOCATION_WINDOW_MINUTES", "120"))
    # R05: Failed followed by successful transaction
    failed_before_success_count: int = int(os.getenv("FAILED_BEFORE_SUCCESS_COUNT", "3"))
    failed_before_success_window_hours: int = 24
    # R07: Unusually high debit activity
    high_debit_zscore: float = float(os.getenv("HIGH_DEBIT_ZSCORE_THRESHOLD", "3.0"))
    high_debit_min_multiplier: float = float(os.getenv("HIGH_DEBIT_MIN_MULTIPLIER", "3.0"))
    high_debit_min_history: int = 5
    high_debit_min_amount: float = 15000.0


@dataclass(frozen=True)
class RiskScoringConfig:
    rule_weights: dict[str, int] = field(
        default_factory=lambda: {
            "R01": 28,  # High-value transaction
            "R02": 22,  # Rapid transactions
            "R03": 24,  # High daily frequency
            "R04": 34,  # Distant location anomaly
            "R05": 30,  # Repeated failed then success
            "R06": 45,  # Inactive / blocked account
            "R07": 28,  # Unusually high debit vs baseline
        }
    )
    low_max: int = 30
    medium_max: int = 60
    high_max: int = 100


# Allowed domain values
VALID_ACCOUNT_TYPES = ("Savings", "Current")
VALID_ACCOUNT_STATUSES = ("Active", "Inactive", "Blocked")
VALID_TRANSACTION_TYPES = ("Credit", "Debit")
VALID_TRANSACTION_MODES = ("UPI", "ATM", "NEFT", "IMPS", "Card")
VALID_TRANSACTION_STATUSES = ("Success", "Failed", "Pending")

# Explicit reversal / refund keywords allowed to carry negative amounts in raw logs
REVERSAL_KEYWORDS = ("refund", "reversal", "chargeback", "cashback reversal", "auto reversal", "rev")

# Indian cities with accurate WGS-84 coordinates (latitude, longitude) and state mapping
INDIAN_CITY_COORDS: dict[str, tuple[float, float, str]] = {
    "Mumbai": (19.0760, 72.8777, "Maharashtra"),
    "Pune": (18.5204, 73.8567, "Maharashtra"),
    "Nagpur": (21.1458, 79.0882, "Maharashtra"),
    "Delhi": (28.6139, 77.2090, "Delhi"),
    "Noida": (28.5355, 77.3910, "Uttar Pradesh"),
    "Lucknow": (26.8467, 80.9462, "Uttar Pradesh"),
    "Kanpur": (26.4499, 80.3319, "Uttar Pradesh"),
    "Bengaluru": (12.9716, 77.5946, "Karnataka"),
    "Mysuru": (12.2958, 76.6394, "Karnataka"),
    "Mangaluru": (12.9141, 74.8560, "Karnataka"),
    "Hyderabad": (17.3850, 78.4867, "Telangana"),
    "Warangal": (17.9689, 79.5941, "Telangana"),
    "Chennai": (13.0827, 80.2707, "Tamil Nadu"),
    "Coimbatore": (11.0168, 76.9558, "Tamil Nadu"),
    "Madurai": (9.9252, 78.1198, "Tamil Nadu"),
    "Kolkata": (22.5726, 88.3639, "West Bengal"),
    "Siliguri": (26.7271, 88.3953, "West Bengal"),
    "Ahmedabad": (23.0225, 72.5714, "Gujarat"),
    "Surat": (21.1702, 72.8311, "Gujarat"),
    "Vadodara": (22.3072, 73.1812, "Gujarat"),
    "Jaipur": (26.9124, 75.7873, "Rajasthan"),
    "Udaipur": (24.5854, 73.7125, "Rajasthan"),
    "Kochi": (9.9312, 76.2673, "Kerala"),
    "Thiruvananthapuram": (8.5241, 76.9366, "Kerala"),
    "Chandigarh": (30.7333, 76.7794, "Chandigarh"),
    "Indore": (22.7196, 75.8577, "Madhya Pradesh"),
    "Bhopal": (23.2599, 77.4126, "Madhya Pradesh"),
    "Patna": (25.5941, 85.1376, "Bihar"),
    "Bhubaneswar": (20.2961, 85.8245, "Odisha"),
    "Guwahati": (26.1445, 91.7362, "Assam"),
}

RANDOM_SEED = int(os.getenv("RANDOM_SEED", "42"))
ETL_BATCH_SIZE = int(os.getenv("ETL_BATCH_SIZE", "2000"))

PATHS = PathConfig()
DB_CONFIG = DatabaseConfig()
DETECTION_CONFIG = DetectionConfig()
RISK_CONFIG = RiskScoringConfig()

DATA_LABEL = "SYNTHETIC DEMONSTRATION DATA - NO REAL PERSONAL OR BANKING INFORMATION"

"""Safe read-only Data Pack loaders and read/write persistence for my_bookings.csv."""

from __future__ import annotations

import csv
from datetime import datetime
import logging
from pathlib import Path
import shutil
from typing import Any

import config

INT_BOOKING_COLUMNS = ("est_min_pkr", "est_max_pkr", "fee_pkr", "refund_pct")

# Map canonical column -> possible Data Pack header spellings (checked in order).
SERVICE_ALIASES = {
    "service_id": ("service_id",),
    "category": ("category",),
    "name": ("name", "service_name"),
    "min_price_pkr": ("min_price_pkr",),
    "max_price_pkr": ("max_price_pkr",),
}
PROVIDER_ALIASES = {
    "provider_id": ("provider_id",),
    "name": ("name", "provider_name"),
    "service_id": ("service_id",),
    "areas_served": ("areas_served",),
    "rating": ("rating", "rating_avg"),
    "verified": ("verified", "is_verified"),
    "years_experience": ("years_experience", "experience_years"),
}
AVAILABILITY_ALIASES = {
    "provider_id": ("provider_id",),
    "date": ("date", "scheduled_for", "slot_date"),
    "slot": ("slot", "slot_time", "time"),
}
CUSTOMER_ALIASES = {
    "customer_id": ("customer_id",),
    "name": ("name", "full_name", "customer_name"),
    "phone": ("phone",),
    "area": ("area",),
    "preferred_language": ("preferred_language",),
}
PAST_BOOKING_ALIASES = {
    "booking_id": ("booking_id",),
    "service_id": ("service_id",),
    "area": ("area",),
    "quoted_price_pkr": ("quoted_price_pkr",),
}


class StorageError(Exception):
    """Raised when saving or reading my_bookings.csv or an export fails (ER-8)."""


def get_logger(log_path: Path = config.LOG_FILE) -> logging.Logger:
    """Configure and return the file logger for unexpected errors (ER-13)."""
    logger = logging.getLogger("sahulat")
    if not logger.handlers:
        logger.setLevel(logging.ERROR)
        handler = logging.FileHandler(log_path, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        logger.addHandler(handler)
    return logger


def log_unexpected_error(exc: Exception, context: str = "") -> None:
    """Write unexpected exception tracebacks to app.log only."""
    get_logger().exception("Unexpected error (%s): %s", context, exc)


def _resolve_columns(headers: set[str], aliases: dict[str, tuple[str, ...]]) -> dict[str, str] | None:
    """Map canonical keys to actual CSV headers, or return None if any key is missing."""
    mapping: dict[str, str] = {}
    for canonical, candidates in aliases.items():
        match = next((col for col in candidates if col in headers), None)
        if match is None:
            return None
        mapping[canonical] = match
    return mapping


def _read_datapack_csv(
    path: Path, aliases: dict[str, tuple[str, ...]]
) -> tuple[list[dict[str, Any]], str | None]:
    """Read a Data Pack CSV strictly read-only, returning ER-9 warning if missing/invalid."""
    if not path.exists():
        return [], f"Missing Data Pack file '{path.name}' in '{path.parent}'."

    try:
        with path.open("r", newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            headers = set(reader.fieldnames or [])
            col_map = _resolve_columns(headers, aliases)
            if col_map is None:
                return [], f"Invalid or changed columns in '{path.name}' inside '{path.parent}'."
            rows = []
            for raw in reader:
                normalized = {canon: str(raw.get(actual, "")).strip() for canon, actual in col_map.items()}
                # Preserve extra columns (e.g. is_available) if present for optional checks.
                for extra_key, extra_val in raw.items():
                    normalized.setdefault(extra_key, str(extra_val or "").strip())
                rows.append(normalized)
        return rows, None
    except (csv.Error, UnicodeDecodeError, OSError):
        return [], f"Could not read Data Pack file '{path.name}' in '{path.parent}'."


def load_services(path: Path = config.SERVICES_FILE) -> tuple[list[dict[str, Any]], str | None]:
    """Load clean/services.csv and convert PKR prices to integers."""
    rows, err = _read_datapack_csv(path, SERVICE_ALIASES)
    if err:
        return [], err
    try:
        for row in rows:
            row["min_price_pkr"] = int(float(row["min_price_pkr"]))
            row["max_price_pkr"] = int(float(row["max_price_pkr"]))
        return rows, None
    except ValueError:
        return [], f"Invalid numeric price values in '{path.name}' inside '{path.parent}'."


def load_providers(path: Path = config.PROVIDERS_FILE) -> tuple[list[dict[str, Any]], str | None]:
    """Load clean/providers.csv and normalize rating, verified flag, and experience."""
    rows, err = _read_datapack_csv(path, PROVIDER_ALIASES)
    if err:
        return [], err
    try:
        for row in rows:
            row["rating"] = float(row["rating"])
            row["years_experience"] = int(float(row["years_experience"]))
            row["verified"] = str(row["verified"]).lower() in {"true", "1", "yes", "verified"}
        return rows, None
    except ValueError:
        return [], f"Invalid provider fields in '{path.name}' inside '{path.parent}'."


def load_availability(path: Path = config.AVAILABILITY_FILE) -> tuple[list[dict[str, Any]], str | None]:
    """Load clean/provider_availability.csv and keep open slots."""
    rows, err = _read_datapack_csv(path, AVAILABILITY_ALIASES)
    if err:
        return [], err
    open_rows = []
    for row in rows:
        avail_flag = str(row.get("is_available", "true")).lower()
        status_flag = str(row.get("status", "available")).lower()
        if avail_flag in {"false", "0", "no"} or status_flag in {"booked", "unavailable"}:
            continue
        row["slot"] = row["slot"][:5]  # Normalize HH:MM:SS -> HH:MM
        open_rows.append(row)
    return open_rows, None


def load_customers(path: Path = config.CUSTOMERS_FILE) -> tuple[list[dict[str, Any]], str | None]:
    """Load clean/customers.csv for customer search and auto-fill."""
    return _read_datapack_csv(path, CUSTOMER_ALIASES)


def load_past_bookings(path: Path = config.PAST_BOOKINGS_FILE) -> tuple[list[dict[str, Any]], str | None]:
    """Load clean/bookings.csv for typical-price band calculations."""
    rows, err = _read_datapack_csv(path, PAST_BOOKING_ALIASES)
    if err:
        return [], err
    try:
        for row in rows:
            row["quoted_price_pkr"] = int(float(row["quoted_price_pkr"]))
        return rows, None
    except ValueError:
        return [], f"Invalid quoted_price_pkr values in '{path.name}' inside '{path.parent}'."


def load_all_datapack(data_pack_dir: Path = config.DATA_PACK_DIR) -> dict[str, Any]:
    """Load all 5 read-only Data Pack CSVs and collect any ER-9 warnings per file."""
    services, svc_err = load_services(data_pack_dir / "services.csv")
    providers, prv_err = load_providers(data_pack_dir / "providers.csv")
    availability, avl_err = load_availability(data_pack_dir / "provider_availability.csv")
    customers, cust_err = load_customers(data_pack_dir / "customers.csv")
    past_bookings, past_err = load_past_bookings(data_pack_dir / "bookings.csv")
    errors = {
        key: msg
        for key, msg in (
            ("services", svc_err),
            ("providers", prv_err),
            ("availability", avl_err),
            ("customers", cust_err),
            ("past_bookings", past_err),
        )
        if msg
    }
    return {
        "services": services,
        "providers": providers,
        "availability": availability,
        "customers": customers,
        "past_bookings": past_bookings,
        "errors": errors,
    }


def _write_empty_my_bookings(path: Path) -> None:
    """Create a fresh my_bookings.csv with the 20 SRD Section 5.2 headers (ER-6)."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(config.MY_BOOKINGS_COLUMNS))
            writer.writeheader()
    except (PermissionError, OSError) as exc:
        raise StorageError("Could not save. Close the file if it is open in Excel and try again") from exc


def _quarantine_corrupt_csv(path: Path) -> Path:
    """Rename corrupt my_bookings.csv to my_bookings_corrupt_<timestamp>.csv (ER-7)."""
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    corrupt_path = path.with_name(f"my_bookings_corrupt_{stamp}.csv")
    path.replace(corrupt_path)
    return corrupt_path


def _parse_my_booking_row(raw: dict[str, str]) -> dict[str, Any]:
    """Parse numeric columns in my_bookings.csv while allowing blank quoted_price_pkr."""
    row: dict[str, Any] = dict(raw)
    for col in INT_BOOKING_COLUMNS:
        val = str(row.get(col, "")).strip()
        row[col] = int(float(val)) if val else 0
    quote_val = str(row.get("quoted_price_pkr", "")).strip()
    row["quoted_price_pkr"] = int(float(quote_val)) if quote_val else ""
    return row


def load_my_bookings(path: Path = config.MY_BOOKINGS_FILE) -> tuple[list[dict[str, Any]], str | None]:
    """Load data/my_bookings.csv safely, recovering from missing or corrupt files (ER-6, ER-7)."""
    if not path.exists():
        _write_empty_my_bookings(path)
        return [], None

    try:
        with path.open("r", newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            headers = set(reader.fieldnames or [])
            if not set(config.MY_BOOKINGS_COLUMNS).issubset(headers):
                raise ValueError("Missing required columns")
            bookings = [_parse_my_booking_row(row) for row in reader]
        return bookings, None
    except (csv.Error, UnicodeDecodeError, ValueError):
        corrupt_copy = _quarantine_corrupt_csv(path)
        _write_empty_my_bookings(path)
        return [], f"my_bookings.csv was corrupt and moved to {corrupt_copy.name}. Created a fresh file."
    except (PermissionError, OSError) as exc:
        raise StorageError("Could not read my_bookings.csv. Close it if open in Excel and try again.") from exc


def save_my_bookings(
    bookings: list[dict[str, Any]],
    path: Path = config.MY_BOOKINGS_FILE,
    backup_path: Path = config.MY_BOOKINGS_BACKUP_FILE,
) -> None:
    """Write backup my_bookings_backup.csv first (FR-54), then save my_bookings.csv (ER-8)."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            shutil.copy2(path, backup_path)
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(config.MY_BOOKINGS_COLUMNS), extrasaction="ignore")
            writer.writeheader()
            writer.writerows(bookings)
    except (PermissionError, OSError) as exc:
        raise StorageError("Could not save. Close the file if it is open in Excel and try again") from exc


def export_summary_report(report_rows: list[dict[str, Any]], path: Path = config.SUMMARY_EXPORT_FILE) -> Path:
    """Write per-service summary rows to exports/sahulat_summary_report.csv (FR-62)."""
    if not report_rows:
        raise StorageError("Nothing to export.")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(report_rows[0].keys()))
            writer.writeheader()
            writer.writerows(report_rows)
        return path
    except (PermissionError, OSError) as exc:
        raise StorageError("Could not save. Close the file if it is open in Excel and try again") from exc

"""Central configuration, file paths, and business constants for Sahulat Booking Planner."""

from __future__ import annotations

from pathlib import Path

# --- Directory & File Paths ---
BASE_DIR = Path(__file__).resolve().parent
DATA_PACK_DIR = BASE_DIR / "data_pack" / "clean"
DATA_DIR = BASE_DIR / "data"
EXPORTS_DIR = BASE_DIR / "exports"

SERVICES_FILE = DATA_PACK_DIR / "services.csv"
PROVIDERS_FILE = DATA_PACK_DIR / "providers.csv"
AVAILABILITY_FILE = DATA_PACK_DIR / "provider_availability.csv"
CUSTOMERS_FILE = DATA_PACK_DIR / "customers.csv"
PAST_BOOKINGS_FILE = DATA_PACK_DIR / "bookings.csv"

MY_BOOKINGS_FILE = DATA_DIR / "my_bookings.csv"
MY_BOOKINGS_BACKUP_FILE = DATA_DIR / "my_bookings_backup.csv"
SUMMARY_EXPORT_FILE = EXPORTS_DIR / "sahulat_summary_report.csv"
LOG_FILE = BASE_DIR / "app.log"

# --- Business Constants (Updated SRD Sections 3 & 4) ---
BOOKING_ID_PREFIX = "B"
BOOKING_ID_START = 900001
ROUNDING_STEP = 50
MIN_TYPICAL_SAMPLE = 5

FREE_CANCEL_MINUTES = 120  # 2 hours 0 minutes = free; 1h 59m = late
HOME_SERVICES_CATEGORY = "Home Services"
HOME_SERVICES_LATE_FEE_PKR = 200
NOSHOW_WAIT_MINUTES = 60

SERVICE_CATEGORIES = (
    "Home Services",
    "Health",
    "Bills & Top-ups",
    "Education",
)

SLOT_TIMES = ("09:00", "11:00", "13:00", "15:00", "17:00", "19:00")

PAYMENT_METHODS = (
    "Raast",
    "JazzCash",
    "Easypaisa",
    "Card",
    "Sahulat Wallet",
    "Cash on Service",
)

STATUS_PENDING = "Pending"
STATUS_IN_PROGRESS = "In Progress"
STATUS_COMPLETED = "Completed"
STATUS_CANCELLED = "Cancelled"
STATUS_NOSHOW = "No-show"
VALID_STATUSES = (
    STATUS_PENDING,
    STATUS_IN_PROGRESS,
    STATUS_COMPLETED,
    STATUS_CANCELLED,
    STATUS_NOSHOW,
)

NAME_MIN_LENGTH = 2
NAME_MAX_LENGTH = 50
NOTES_MAX_LENGTH = 200
PHONE_DIGITS_LENGTH = 11
PHONE_PREFIX = "03"

MY_BOOKINGS_COLUMNS = (
    "booking_id",
    "customer_id",
    "customer_name",
    "phone",
    "provider_id",
    "service_id",
    "area",
    "booked_at",
    "scheduled_for",
    "slot",
    "status",
    "est_min_pkr",
    "est_max_pkr",
    "quoted_price_pkr",
    "payment_method",
    "channel",
    "cancelled_at",
    "fee_pkr",
    "refund_pct",
    "notes",
)

FAQ_PRICING_NOTE = "This is a price range. The provider confirms the final quote before starting."

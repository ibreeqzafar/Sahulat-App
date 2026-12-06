"""Core business rules for Sahulat Booking Planner (Data Pack SRD v1.0)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
import math
import re
from typing import Any

import config


class ValidationError(Exception):
    """Raised when input validation or booking/cancellation rules fail."""

    def __init__(self, message: str, errors: dict[str, str] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.errors = errors if errors is not None else {"general": message}


def round_to_50(amount: float | int | Decimal) -> int:
    """Round an amount to the nearest PKR 50 using commercial half-up rounding."""
    step = Decimal(config.ROUNDING_STEP)
    scaled = (Decimal(str(amount)) / step).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(scaled * step)


def format_pkr(amount: int | float) -> str:
    """Format a PKR amount with comma separators (e.g. PKR 2,500)."""
    return f"PKR {int(amount):,}"


def format_pkr_range(min_amount: int | float, max_amount: int | float) -> str:
    """Format a PKR range string (e.g. PKR 2,500 – PKR 6,000)."""
    return f"{format_pkr(min_amount)} – {format_pkr(max_amount)}"


def _linear_percentile(sorted_vals: list[int], q: float) -> float:
    """Compute quantile q in [0, 1] using linear interpolation matching pandas."""
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    idx = q * (len(sorted_vals) - 1)
    lo = math.floor(idx)
    hi = math.ceil(idx)
    if lo == hi:
        return float(sorted_vals[lo])
    return sorted_vals[lo] + (idx - lo) * (sorted_vals[hi] - sorted_vals[lo])


def parse_areas_served(areas_text: str) -> list[str]:
    """Split a provider's areas_served string into clean area names."""
    return [part.strip() for part in re.split(r"[,;|]", str(areas_text or "")) if part.strip()]


def get_all_areas(providers: list[dict[str, Any]], past_bookings: list[dict[str, Any]] | None = None) -> list[str]:
    """Collect sorted unique Karachi areas from Data Pack providers and past bookings."""
    areas: set[str] = set()
    for row in providers:
        areas.update(parse_areas_served(row.get("areas_served", "")))
    for row in past_bookings or []:
        area = str(row.get("area", "")).strip()
        if area:
            areas.add(area)
    return sorted(areas)


def get_service_by_id(services: list[dict[str, Any]], service_id: str) -> dict[str, Any]:
    """Return a service record by service_id or raise ValidationError."""
    cleaned = (service_id or "").strip().upper()
    if not cleaned:
        raise ValidationError("This field is required", errors={"service": "This field is required"})
    for svc in services:
        if str(svc.get("service_id", "")).upper() == cleaned:
            return svc
    raise ValidationError(f"Unknown service '{service_id}'.", errors={"service": f"Unknown service '{service_id}'."})


def get_services_by_category(services: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """Group services into the 4 Data Pack categories preserving order."""
    grouped: dict[str, list[dict[str, Any]]] = {cat: [] for cat in config.SERVICE_CATEGORIES}
    for svc in services:
        cat = str(svc.get("category", "")).strip()
        grouped.setdefault(cat, []).append(svc)
    return {cat: items for cat, items in grouped.items() if items}


def calculate_estimate(
    service_id: str,
    area: str,
    services: list[dict[str, Any]],
    past_bookings: list[dict[str, Any]],
) -> dict[str, Any]:
    """Return catalogue PKR range and typical band (25th/50th/75th) from past bookings."""
    svc = get_service_by_id(services, service_id)
    clean_area = (area or "").strip()
    if not clean_area:
        raise ValidationError("This field is required", errors={"area": "This field is required"})

    area_quotes = sorted(
        int(row["quoted_price_pkr"])
        for row in past_bookings
        if str(row.get("service_id", "")).upper() == svc["service_id"].upper()
        and str(row.get("area", "")).strip().lower() == clean_area.lower()
    )
    used_fallback = False
    if len(area_quotes) < config.MIN_TYPICAL_SAMPLE:
        used_fallback = True
        area_quotes = sorted(
            int(row["quoted_price_pkr"])
            for row in past_bookings
            if str(row.get("service_id", "")).upper() == svc["service_id"].upper()
        )

    p25 = round_to_50(_linear_percentile(area_quotes, 0.25)) if area_quotes else svc["min_price_pkr"]
    med = round_to_50(_linear_percentile(area_quotes, 0.50)) if area_quotes else svc["min_price_pkr"]
    p75 = round_to_50(_linear_percentile(area_quotes, 0.75)) if area_quotes else svc["max_price_pkr"]

    return {
        "service_id": svc["service_id"],
        "service_name": svc["name"],
        "category": svc["category"],
        "area": clean_area,
        "min_price_pkr": int(svc["min_price_pkr"]),
        "max_price_pkr": int(svc["max_price_pkr"]),
        "formatted_range": format_pkr_range(svc["min_price_pkr"], svc["max_price_pkr"]),
        "typical_p25": p25,
        "typical_median": med,
        "typical_p75": p75,
        "formatted_typical_band": format_pkr_range(p25, p75),
        "sample_count": len(area_quotes),
        "used_all_areas_fallback": used_fallback,
        "note": config.FAQ_PRICING_NOTE,
    }


def find_matching_providers(
    service_id: str,
    area: str,
    providers: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Return providers covering service_id and area, sorted highest rating first."""
    target_sid = (service_id or "").strip().upper()
    target_area = (area or "").strip().lower()
    matches = [
        p
        for p in providers
        if str(p.get("service_id", "")).upper() == target_sid
        and target_area in {a.lower() for a in parse_areas_served(p.get("areas_served", ""))}
    ]
    return sorted(matches, key=lambda p: (-float(p["rating"]), -int(p["years_experience"])))


def get_areas_with_providers(service_id: str, providers: list[dict[str, Any]]) -> list[str]:
    """Return sorted areas that have at least one provider for service_id (ER-4)."""
    target_sid = (service_id or "").strip().upper()
    areas: set[str] = set()
    for p in providers:
        if str(p.get("service_id", "")).upper() == target_sid:
            areas.update(parse_areas_served(p.get("areas_served", "")))
    return sorted(areas)


def get_availability_window(availability: list[dict[str, Any]]) -> tuple[str, str] | None:
    """Return (earliest_date, latest_date) found in provider_availability.csv."""
    dates = sorted({str(row.get("date", "")).strip() for row in availability if row.get("date")})
    if not dates:
        return None
    return dates[0], dates[-1]


def is_slot_taken(
    provider_id: str,
    scheduled_for: str,
    slot: str,
    my_bookings: list[dict[str, Any]],
) -> bool:
    """Return True if an active (non-Cancelled) booking holds this provider's slot."""
    pid = (provider_id or "").strip().upper()
    for row in my_bookings:
        if row.get("status") == config.STATUS_CANCELLED:
            continue
        if (
            str(row.get("provider_id", "")).upper() == pid
            and str(row.get("scheduled_for", "")).strip() == scheduled_for
            and str(row.get("slot", "")).strip()[:5] == slot[:5]
        ):
            return True
    return False


def get_free_slots_for_provider(
    provider_id: str,
    availability: list[dict[str, Any]],
    my_bookings: list[dict[str, Any]],
    now: datetime | None = None,
) -> list[dict[str, str]]:
    """Return future, unbooked availability slots for provider_id sorted chronologically."""
    ref_now = now or datetime.now()
    pid = (provider_id or "").strip().upper()
    free: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()

    for row in availability:
        if str(row.get("provider_id", "")).upper() != pid:
            continue
        date_str = str(row.get("date", "")).strip()
        slot_str = str(row.get("slot", "")).strip()[:5]
        if not date_str or not slot_str or (date_str, slot_str) in seen:
            continue
        try:
            slot_dt = datetime.strptime(f"{date_str} {slot_str}", "%Y-%m-%d %H:%M")
        except ValueError:
            continue
        if slot_dt <= ref_now:
            continue
        if is_slot_taken(pid, date_str, slot_str, my_bookings):
            continue
        seen.add((date_str, slot_str))
        free.append({"date": date_str, "slot": slot_str})

    return sorted(free, key=lambda item: (item["date"], item["slot"]))


def validate_customer_name(name: str) -> str:
    """Validate customer name (2-50 chars, letters and spaces only)."""
    cleaned = " ".join((name or "").strip().split())
    if not cleaned:
        raise ValidationError("This field is required", errors={"customer_name": "This field is required"})
    if not re.fullmatch(r"[A-Za-z ]+", cleaned):
        msg = "Name may contain letters and spaces only"
        raise ValidationError(msg, errors={"customer_name": msg})
    if not (config.NAME_MIN_LENGTH <= len(cleaned) <= config.NAME_MAX_LENGTH):
        msg = f"Name must be between {config.NAME_MIN_LENGTH} and {config.NAME_MAX_LENGTH} characters"
        raise ValidationError(msg, errors={"customer_name": msg})
    return cleaned


def validate_phone(phone: str) -> str:
    """Validate 11-digit Pakistani mobile starting with 03; return 03XX-XXXXXXX."""
    raw = (phone or "").strip()
    if not raw:
        raise ValidationError("This field is required", errors={"phone": "This field is required"})
    digits = re.sub(r"[\s-]+", "", raw)
    if (
        len(digits) != config.PHONE_DIGITS_LENGTH
        or not digits.isdigit()
        or not digits.startswith(config.PHONE_PREFIX)
    ):
        msg = "Enter a valid 11-digit mobile starting with 03 (e.g. 0300-1234567)"
        raise ValidationError(msg, errors={"phone": msg})
    return f"{digits[:4]}-{digits[4:]}"


def mask_phone(phone: str) -> str:
    """Mask middle digits for UI tables (e.g. 0300-XXX4567) per NFR-7."""
    digits = re.sub(r"\D", "", str(phone or ""))
    if len(digits) == config.PHONE_DIGITS_LENGTH:
        return f"{digits[:4]}-XXX{digits[7:]}"
    return str(phone or "")


def validate_notes(notes: str | None) -> str:
    """Validate optional notes (up to 200 characters)."""
    cleaned = (notes or "").strip()
    if len(cleaned) > config.NOTES_MAX_LENGTH:
        msg = f"Notes must be {config.NOTES_MAX_LENGTH} characters or fewer"
        raise ValidationError(msg, errors={"notes": msg})
    return cleaned


def search_customers(customers: list[dict[str, Any]], query: str) -> list[dict[str, Any]]:
    """Search clean/customers.csv by customer_id, name, or phone (FR-31)."""
    q = (query or "").strip().lower()
    if not q:
        return []
    q_digits = re.sub(r"[\s-]+", "", q)
    matches = []
    for row in customers:
        phone_digits = re.sub(r"[\s-]+", "", str(row.get("phone", "")))
        if (
            q in str(row.get("customer_id", "")).lower()
            or q in str(row.get("name", "")).lower()
            or (q_digits and q_digits in phone_digits)
        ):
            matches.append(row)
    return matches[:25]


def generate_booking_id(my_bookings: list[dict[str, Any]]) -> str:
    """Generate the next unique ID from B900001 upwards so it never clashes with Data Pack."""
    highest = config.BOOKING_ID_START - 1
    for row in my_bookings:
        bid = str(row.get("booking_id", "")).strip().upper()
        if bid.startswith(config.BOOKING_ID_PREFIX) and bid[1:].isdigit():
            highest = max(highest, int(bid[1:]))
    return f"{config.BOOKING_ID_PREFIX}{highest + 1}"


def _collect(errors: dict[str, str], fn: Any, *args: Any) -> Any:
    """Run a field validator and capture any ValidationError without stopping early."""
    try:
        return fn(*args)
    except ValidationError as exc:
        errors.update(exc.errors)
        return None


def validate_booking_inputs(
    customer_name: str,
    phone: str,
    area: str,
    service_id: str,
    provider_id: str,
    scheduled_for: str,
    slot: str,
    payment_method: str,
    services: list[dict[str, Any]],
    providers: list[dict[str, Any]],
    availability: list[dict[str, Any]],
    my_bookings: list[dict[str, Any]],
    notes: str = "",
    now: datetime | None = None,
) -> dict[str, Any]:
    """Validate all booking inputs and verify provider coverage and slot availability."""
    errors: dict[str, str] = {}
    clean_name = _collect(errors, validate_customer_name, customer_name)
    clean_phone = _collect(errors, validate_phone, phone)
    clean_notes = _collect(errors, validate_notes, notes)
    svc = _collect(errors, get_service_by_id, services, service_id)

    clean_area = (area or "").strip()
    if not clean_area:
        errors["area"] = "This field is required"

    if svc and clean_area:
        matching_providers = find_matching_providers(svc["service_id"], clean_area, providers)
        if not matching_providers:
            alt_areas = ", ".join(get_areas_with_providers(svc["service_id"], providers))
            errors["provider"] = f"No provider available here yet. Try: {alt_areas}"
        elif not any(p["provider_id"].upper() == (provider_id or "").strip().upper() for p in matching_providers):
            errors["provider"] = "This field is required"

    if not (scheduled_for or "").strip() or not (slot or "").strip():
        errors["slot"] = "This field is required"
    elif "provider" not in errors:
        free_slots = get_free_slots_for_provider(provider_id, availability, my_bookings, now=now)
        if is_slot_taken(provider_id, scheduled_for, slot, my_bookings):
            errors["slot"] = "This slot was just taken"
        elif not any(s["date"] == scheduled_for and s["slot"] == slot[:5] for s in free_slots):
            errors["slot"] = "Selected slot is not available"

    if payment_method not in config.PAYMENT_METHODS:
        errors["payment_method"] = f"Choose a valid payment method: {', '.join(config.PAYMENT_METHODS)}"

    if errors:
        raise ValidationError("; ".join(errors.values()), errors=errors)

    return {
        "customer_name": clean_name,
        "phone": clean_phone,
        "area": clean_area,
        "service": svc,
        "provider_id": provider_id.strip().upper(),
        "scheduled_for": scheduled_for.strip(),
        "slot": slot.strip()[:5],
        "payment_method": payment_method,
        "notes": clean_notes,
    }


def create_booking(
    my_bookings: list[dict[str, Any]],
    customer_name: str,
    phone: str,
    area: str,
    service_id: str,
    provider_id: str,
    scheduled_for: str,
    slot: str,
    payment_method: str,
    services: list[dict[str, Any]],
    providers: list[dict[str, Any]],
    availability: list[dict[str, Any]],
    customer_id: str = "NEW",
    notes: str = "",
    now: datetime | None = None,
) -> dict[str, Any]:
    """Validate inputs, freeze catalogue range, and return a Pending booking dict."""
    ref_now = now or datetime.now()
    clean = validate_booking_inputs(
        customer_name, phone, area, service_id, provider_id, scheduled_for, slot,
        payment_method, services, providers, availability, my_bookings, notes=notes, now=ref_now,
    )
    svc = clean["service"]
    return {
        "booking_id": generate_booking_id(my_bookings),
        "customer_id": (customer_id or "NEW").strip() or "NEW",
        "customer_name": clean["customer_name"],
        "phone": clean["phone"],
        "provider_id": clean["provider_id"],
        "service_id": svc["service_id"],
        "area": clean["area"],
        "booked_at": ref_now.isoformat(timespec="seconds"),
        "scheduled_for": clean["scheduled_for"],
        "slot": clean["slot"],
        "status": config.STATUS_PENDING,
        "est_min_pkr": int(svc["min_price_pkr"]),
        "est_max_pkr": int(svc["max_price_pkr"]),
        "quoted_price_pkr": "",
        "payment_method": clean["payment_method"],
        "channel": "App",
        "cancelled_at": "",
        "fee_pkr": 0,
        "refund_pct": 0,
        "notes": clean["notes"],
    }


def find_booking_by_id(my_bookings: list[dict[str, Any]], booking_id: str) -> dict[str, Any] | None:
    """Return booking matching booking_id (case-insensitive), or None."""
    target = (booking_id or "").strip().upper()
    for row in my_bookings:
        if str(row.get("booking_id", "")).strip().upper() == target:
            return row
    return None


def _slot_datetime(booking: dict[str, Any]) -> datetime:
    """Combine scheduled_for and slot into a datetime object."""
    return datetime.strptime(f"{booking['scheduled_for']} {str(booking['slot'])[:5]}", "%Y-%m-%d %H:%M")


def calculate_cancellation_fee(
    booking: dict[str, Any] | None,
    services: list[dict[str, Any]],
    now: datetime | None = None,
) -> dict[str, Any]:
    """Apply Data Pack 2-hour rule: free >= 120 min, PKR 200 < 120 min for Home Services."""
    if booking is None:
        raise ValidationError("Booking not found.", errors={"booking_id": "Booking not found."})

    status = booking.get("status")
    if status == config.STATUS_CANCELLED:
        raise ValidationError("This booking is already cancelled.", errors={"status": "Already cancelled."})
    if status != config.STATUS_PENDING:
        raise ValidationError(f"Only Pending bookings can be cancelled (current status: {status}).")

    ref_now = now or datetime.now()
    slot_dt = _slot_datetime(booking)
    minutes_left = int((slot_dt - ref_now).total_seconds() // 60)

    if minutes_left < 0:
        minutes_past = int((ref_now - slot_dt).total_seconds() // 60)
        hint = " You can report a No-show for a 100% refund." if minutes_past >= config.NOSHOW_WAIT_MINUTES else ""
        raise ValidationError(f"Cancellation is closed because the slot has already started.{hint}")

    svc = get_service_by_id(services, booking["service_id"])
    category = svc["category"]
    if minutes_left >= config.FREE_CANCEL_MINUTES:
        fee_pkr = 0
        rule = "2 hours or more before slot: Free cancellation (PKR 0)"
        policy_idx = 0
    elif category == config.HOME_SERVICES_CATEGORY:
        fee_pkr = config.HOME_SERVICES_LATE_FEE_PKR
        rule = "Less than 2 hours before slot (Home Services): PKR 200 late fee"
        policy_idx = 1
    else:
        fee_pkr = 0
        rule = f"Less than 2 hours before slot ({category}): PKR 0 late fee"
        policy_idx = 2

    return {
        "minutes_left": minutes_left,
        "hours_left_text": f"{minutes_left // 60}h {minutes_left % 60}m",
        "category": category,
        "fee_pkr": fee_pkr,
        "rule": rule,
        "policy_idx": policy_idx,
    }


def cancel_booking(
    my_bookings: list[dict[str, Any]],
    booking_id: str,
    services: list[dict[str, Any]],
    now: datetime | None = None,
    reason: str = "",
) -> dict[str, Any]:
    """Cancel a Pending booking, record fee_pkr and cancelled_at, freeing the slot."""
    booking = find_booking_by_id(my_bookings, booking_id)
    ref_now = now or datetime.now()
    fee_info = calculate_cancellation_fee(booking, services, now=ref_now)

    assert booking is not None
    booking["status"] = config.STATUS_CANCELLED
    booking["cancelled_at"] = ref_now.isoformat(timespec="seconds")
    booking["fee_pkr"] = fee_info["fee_pkr"]

    clean_reason = (reason or "").strip()
    if clean_reason:
        existing = str(booking.get("notes", "")).strip()
        combined = f"{existing} | Cancel reason: {clean_reason}" if existing else f"Cancel reason: {clean_reason}"
        booking["notes"] = combined[:config.NOTES_MAX_LENGTH]
    return fee_info


def reschedule_booking(
    my_bookings: list[dict[str, Any]],
    booking_id: str,
    new_date: str,
    new_slot: str,
    availability: list[dict[str, Any]],
    now: datetime | None = None,
) -> dict[str, Any]:
    """Reschedule a Pending booking >= 2 hours ahead to another free slot at PKR 0 (FR-49)."""
    booking = find_booking_by_id(my_bookings, booking_id)
    if booking is None:
        raise ValidationError("Booking not found.")
    if booking.get("status") != config.STATUS_PENDING:
        raise ValidationError("Only Pending bookings can be rescheduled.")

    ref_now = now or datetime.now()
    minutes_left = int((_slot_datetime(booking) - ref_now).total_seconds() // 60)
    if minutes_left < config.FREE_CANCEL_MINUTES:
        raise ValidationError("Rescheduling is only available 2 hours or more before the slot.")

    free_slots = get_free_slots_for_provider(booking["provider_id"], availability, my_bookings, now=ref_now)
    if not any(s["date"] == new_date and s["slot"] == new_slot[:5] for s in free_slots):
        raise ValidationError("Selected new slot is not available for this provider.")

    booking["scheduled_for"] = new_date
    booking["slot"] = new_slot[:5]
    return booking


def report_no_show(
    my_bookings: list[dict[str, Any]],
    booking_id: str,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Mark a Pending booking No-show (100% refund) once 60+ minutes past slot start (FR-48)."""
    booking = find_booking_by_id(my_bookings, booking_id)
    if booking is None:
        raise ValidationError("Booking not found.")
    if booking.get("status") != config.STATUS_PENDING:
        raise ValidationError(f"Only Pending bookings can be marked No-show (current status: {booking.get('status')}).")

    ref_now = now or datetime.now()
    minutes_past = int((ref_now - _slot_datetime(booking)).total_seconds() // 60)
    if minutes_past < config.NOSHOW_WAIT_MINUTES:
        raise ValidationError(
            f"No-show can only be reported {config.NOSHOW_WAIT_MINUTES} minutes after slot start "
            f"({max(0, minutes_past)} minutes elapsed)."
        )

    booking["status"] = config.STATUS_NOSHOW
    booking["refund_pct"] = 100
    return booking


def update_booking_status(
    my_bookings: list[dict[str, Any]],
    booking_id: str,
    new_status: str,
) -> dict[str, Any]:
    """Move Pending -> In Progress or Pending/In Progress -> Completed (FR-3B)."""
    booking = find_booking_by_id(my_bookings, booking_id)
    if booking is None:
        raise ValidationError("Booking not found.")
    current = booking.get("status")
    allowed = {
        config.STATUS_IN_PROGRESS: {config.STATUS_PENDING},
        config.STATUS_COMPLETED: {config.STATUS_PENDING, config.STATUS_IN_PROGRESS},
    }
    if new_status not in allowed or current not in allowed[new_status]:
        raise ValidationError(f"Cannot move booking from '{current}' to '{new_status}'.")
    booking["status"] = new_status
    return booking


def record_final_quote(
    my_bookings: list[dict[str, Any]],
    booking_id: str,
    quote_pkr: Any,
) -> dict[str, Any]:
    """Save provider's confirmed quote and flag whether it lies outside the range (FR-3C)."""
    booking = find_booking_by_id(my_bookings, booking_id)
    if booking is None:
        raise ValidationError("Booking not found.")
    try:
        if isinstance(quote_pkr, bool):
            raise ValueError("bool")
        parsed = int(quote_pkr)
        if parsed <= 0:
            raise ValueError("non-positive")
    except (TypeError, ValueError):
        raise ValidationError("Quoted price must be a positive whole PKR amount.")

    booking["quoted_price_pkr"] = parsed
    outside = not (int(booking["est_min_pkr"]) <= parsed <= int(booking["est_max_pkr"]))
    return {"booking": booking, "outside_range": outside}


def filter_bookings(
    my_bookings: list[dict[str, Any]],
    query: str = "",
    status: str = "All",
    service_id: str = "All",
    date_filter: Any = None,
) -> list[dict[str, Any]]:
    """Filter my_bookings by search text (ID, name, phone), status, service, and date."""
    q = (query or "").strip().lower()
    q_digits = re.sub(r"[\s-]+", "", q)
    results: list[dict[str, Any]] = []

    for row in my_bookings:
        if status and status != "All" and row.get("status") != status:
            continue
        if service_id and service_id != "All" and row.get("service_id") != service_id:
            continue
        if date_filter and str(row.get("scheduled_for", "")) != str(date_filter):
            continue
        phone_digits = re.sub(r"[\s-]+", "", str(row.get("phone", "")))
        if q and not (
            q in str(row.get("booking_id", "")).lower()
            or q in str(row.get("customer_name", "")).lower()
            or (q_digits and q_digits in phone_digits)
        ):
            continue
        results.append(row)
    return results


def compute_dashboard_metrics(my_bookings: list[dict[str, Any]]) -> dict[str, int]:
    """Compute summary counts, completed service value, and fees collected (FR-60)."""
    total_fees_pkr = sum(int(b.get("fee_pkr", 0)) for b in my_bookings)
    completed_min = 0
    completed_max = 0
    for b in my_bookings:
        if b.get("status") != config.STATUS_COMPLETED:
            continue
        quote = b.get("quoted_price_pkr", "")
        if quote != "" and quote is not None:
            completed_min += int(quote)
            completed_max += int(quote)
        else:
            completed_min += int(b.get("est_min_pkr", 0))
            completed_max += int(b.get("est_max_pkr", 0))

    return {
        "total_bookings": len(my_bookings),
        "pending": sum(1 for b in my_bookings if b.get("status") == config.STATUS_PENDING),
        "in_progress": sum(1 for b in my_bookings if b.get("status") == config.STATUS_IN_PROGRESS),
        "completed": sum(1 for b in my_bookings if b.get("status") == config.STATUS_COMPLETED),
        "cancelled": sum(1 for b in my_bookings if b.get("status") == config.STATUS_CANCELLED),
        "noshow": sum(1 for b in my_bookings if b.get("status") == config.STATUS_NOSHOW),
        "total_est_min": sum(int(b.get("est_min_pkr", 0)) for b in my_bookings),
        "total_est_max": sum(int(b.get("est_max_pkr", 0)) for b in my_bookings),
        "total_fees_pkr": total_fees_pkr,
        "completed_min_pkr": completed_min,
        "completed_max_pkr": completed_max,
    }


def build_summary_report(
    my_bookings: list[dict[str, Any]],
    services: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Aggregate per-service counts, estimated values, and cancellation fees (FR-62)."""
    rows: list[dict[str, Any]] = []
    for svc in services:
        sid = svc["service_id"]
        matching = [b for b in my_bookings if b.get("service_id") == sid]
        rows.append(
            {
                "service_id": sid,
                "service_name": svc["name"],
                "category": svc["category"],
                "total_bookings": len(matching),
                "pending": sum(1 for b in matching if b.get("status") == config.STATUS_PENDING),
                "in_progress": sum(1 for b in matching if b.get("status") == config.STATUS_IN_PROGRESS),
                "completed": sum(1 for b in matching if b.get("status") == config.STATUS_COMPLETED),
                "cancelled": sum(1 for b in matching if b.get("status") == config.STATUS_CANCELLED),
                "noshow": sum(1 for b in matching if b.get("status") == config.STATUS_NOSHOW),
                "total_est_min_pkr": sum(int(b.get("est_min_pkr", 0)) for b in matching),
                "total_est_max_pkr": sum(int(b.get("est_max_pkr", 0)) for b in matching),
                "total_fees_pkr": sum(int(b.get("fee_pkr", 0)) for b in matching),
            }
        )
    return rows

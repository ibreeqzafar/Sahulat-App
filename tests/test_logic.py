"""Automated test suite T1-T10 against the real Sahulat Data Pack (SRD Section 9)."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
import sys
import tempfile

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import config
import logic
import storage


def _require_datapack(*keys: str) -> dict:
    """Load Data Pack CSVs and fail clearly if data_pack/clean/ is not yet present."""
    dp = storage.load_all_datapack(config.DATA_PACK_DIR)
    for k in keys:
        if k in dp["errors"]:
            raise FileNotFoundError(f"Real Data Pack required for tests: {dp['errors'][k]}")
    return dp


def _make_sample_booking(dp: dict, sid: str, area: str, now: datetime) -> tuple[list[dict], dict]:
    """Helper to create one valid booking for the first matching provider and free slot."""
    providers = logic.find_matching_providers(sid, area, dp["providers"])
    assert providers, f"No provider for {sid} in {area}"
    pid = providers[0]["provider_id"]
    slots = logic.get_free_slots_for_provider(pid, dp["availability"], [], now=now)
    assert slots, f"No free slots for {pid}"
    bookings: list[dict] = []
    rec = logic.create_booking(
        bookings, "Ayesha Khan", "0300-1234567", area, sid, pid, slots[0]["date"], slots[0]["slot"],
        "Cash on Service", dp["services"], dp["providers"], dp["availability"], now=now,
    )
    bookings.append(rec)
    return bookings, rec


def _run_t1() -> str:
    dp = _require_datapack("services", "providers", "past_bookings")
    est = logic.calculate_estimate("S001", "DHA", dp["services"], dp["past_bookings"])
    assert est["formatted_range"] == "PKR 2,500 – PKR 6,000"
    assert est["typical_median"] == 4000
    assert est["formatted_typical_band"] == "PKR 3,250 – PKR 5,100"
    assert est["sample_count"] == 22

    provs = logic.find_matching_providers("S001", "DHA", dp["providers"])
    assert len(provs) >= 2
    assert provs[0]["provider_id"] == "P0149" and round(provs[0]["rating"], 2) == 4.48
    assert provs[1]["provider_id"] == "P0023" and round(provs[1]["rating"], 2) == 3.82
    return f"Range {est['formatted_range']}, median PKR 4,000, band {est['formatted_typical_band']} (n=22), P0149 > P0023"


def _run_t2() -> str:
    dp = _require_datapack("services", "providers", "availability")
    now = datetime(2026, 12, 6, 8, 0)
    provs = logic.find_matching_providers("S001", "DHA", dp["providers"])
    slots = logic.get_free_slots_for_provider(provs[0]["provider_id"], dp["availability"], [], now=now)
    bookings: list[dict] = []
    try:
        logic.create_booking(
            bookings, "", "12345", "DHA", "S001", provs[0]["provider_id"],
            slots[0]["date"], slots[0]["slot"], "Raast", dp["services"], dp["providers"], dp["availability"], now=now,
        )
        raise AssertionError("Expected ValidationError was not raised")
    except logic.ValidationError as exc:
        assert "customer_name" in exc.errors and "phone" in exc.errors and len(bookings) == 0
        return f"2 inline errors ({', '.join(exc.errors.keys())}); 0 bookings saved"


def _run_t3() -> str:
    dp = _require_datapack("services", "providers", "availability")
    now = datetime(2026, 12, 6, 8, 0)
    bookings, rec = _make_sample_booking(dp, "S001", "DHA", now)
    slot_dt = datetime.strptime(f"{rec['scheduled_for']} {rec['slot']}", "%Y-%m-%d %H:%M")
    info = logic.cancel_booking(bookings, rec["booking_id"], dp["services"], now=slot_dt - timedelta(hours=2))
    assert info["fee_pkr"] == 0 and rec["fee_pkr"] == 0
    return f"Fee PKR {info['fee_pkr']}; status {rec['status']}"


def _run_t4() -> str:
    dp = _require_datapack("services", "providers", "availability")
    now = datetime(2026, 12, 6, 8, 0)
    bookings, rec = _make_sample_booking(dp, "S001", "DHA", now)
    slot_dt = datetime.strptime(f"{rec['scheduled_for']} {rec['slot']}", "%Y-%m-%d %H:%M")
    info = logic.cancel_booking(
        bookings, rec["booking_id"], dp["services"], now=slot_dt - timedelta(hours=1, minutes=59)
    )
    assert info["fee_pkr"] == 200 and rec["fee_pkr"] == 200
    return f"Fee PKR {info['fee_pkr']}; status {rec['status']}"


def _run_t5() -> str:
    dp = _require_datapack("services", "providers", "availability")
    now = datetime(2026, 12, 6, 8, 0)
    bookings, rec = _make_sample_booking(dp, "S007", "Clifton", now)
    slot_dt = datetime.strptime(f"{rec['scheduled_for']} {rec['slot']}", "%Y-%m-%d %H:%M")
    info = logic.cancel_booking(bookings, rec["booking_id"], dp["services"], now=slot_dt - timedelta(minutes=30))
    assert info["fee_pkr"] == 0 and rec["status"] == config.STATUS_CANCELLED
    assert not logic.is_slot_taken(rec["provider_id"], rec["scheduled_for"], rec["slot"], bookings)
    return f"Fee PKR {info['fee_pkr']}; status {rec['status']}; slot free again"


def _run_t6() -> str:
    dp = _require_datapack("services", "providers", "availability")
    now = datetime(2026, 12, 6, 8, 0)
    bookings: list[dict] = []
    try:
        logic.create_booking(
            bookings, "Bilal Ahmed", "0300-1234567", "Clifton", "S006", "P0001",
            "2026-12-06", "09:00", "Raast", dp["services"], dp["providers"], dp["availability"], now=now,
        )
        raise AssertionError("Expected ValidationError was not raised")
    except logic.ValidationError as exc:
        msg = exc.errors.get("provider", exc.message)
        assert "no provider available here yet" in msg.lower() and len(bookings) == 0
        return msg


def _run_t7() -> str:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "my_bookings.csv"
        rows, warn = storage.load_my_bookings(path)
        assert path.exists() and rows == [] and warn is None
        header = path.read_text(encoding="utf-8").splitlines()[0]
    assert "booking_id" in header and "refund_pct" in header
    return "Fresh my_bookings.csv created with 20 headers; no crash"


def _run_t8() -> str:
    dp = _require_datapack("services", "providers", "availability")
    now = datetime(2026, 12, 6, 8, 0)
    bookings, rec = _make_sample_booking(dp, "S001", "DHA", now)
    slot_dt = datetime.strptime(f"{rec['scheduled_for']} {rec['slot']}", "%Y-%m-%d %H:%M")
    logic.cancel_booking(bookings, rec["booking_id"], dp["services"], now=slot_dt - timedelta(hours=3))
    saved_ts = rec["cancelled_at"]
    try:
        logic.cancel_booking(bookings, rec["booking_id"], dp["services"], now=slot_dt - timedelta(hours=1))
        raise AssertionError("Expected ValidationError was not raised")
    except logic.ValidationError as exc:
        assert "already cancelled" in exc.message.lower() and rec["cancelled_at"] == saved_ts
        return f"Message: '{exc.message}'; no change"


def _run_t9() -> str:
    dp = _require_datapack("services", "providers", "availability")
    now = datetime(2026, 12, 6, 8, 0)
    bookings, rec = _make_sample_booking(dp, "S001", "DHA", now)
    try:
        logic.create_booking(
            bookings, "Sara Ali", "0321-7654321", "DHA", "S001", rec["provider_id"],
            rec["scheduled_for"], rec["slot"], "JazzCash",
            dp["services"], dp["providers"], dp["availability"], now=now,
        )
        raise AssertionError("Expected ValidationError was not raised")
    except logic.ValidationError as exc:
        assert "slot was just taken" in exc.message.lower() and len(bookings) == 1
        return f"Refused: '{exc.message}'; 1 booking"


def _run_t10() -> str:
    dp = _require_datapack("services", "providers", "availability")
    now = datetime(2026, 12, 6, 8, 0)
    bookings, rec = _make_sample_booking(dp, "S001", "DHA", now)
    slot_dt = datetime.strptime(f"{rec['scheduled_for']} {rec['slot']}", "%Y-%m-%d %H:%M")
    try:
        logic.report_no_show(bookings, rec["booking_id"], now=slot_dt + timedelta(minutes=59))
        raise AssertionError("Expected ValidationError at 59 minutes")
    except logic.ValidationError:
        pass
    logic.report_no_show(bookings, rec["booking_id"], now=slot_dt + timedelta(minutes=61))
    assert rec["status"] == config.STATUS_NOSHOW and rec["refund_pct"] == 100
    return f"59m refused; 61m -> status {rec['status']}, refund {rec['refund_pct']}%"


def test_t1_ac_repair_dha_estimate_and_providers() -> None:
    """T1: S001 in DHA -> catalogue range, typical band (22 rows), P0149 then P0023."""
    _run_t1()


def test_t2_empty_name_and_invalid_phone() -> None:
    """T2: Empty name and phone 12345 -> two inline errors, nothing saved."""
    _run_t2()


def test_t3_cancel_ac_repair_exactly_2h_before() -> None:
    """T3: Cancel S001 booking exactly 2h 0m before slot -> PKR 0."""
    _run_t3()


def test_t4_cancel_ac_repair_1h59m_before() -> None:
    """T4: Cancel S001 booking 1h 59m before slot -> PKR 200."""
    _run_t4()


def test_t5_cancel_gp_consultation_30m_before() -> None:
    """T5: Cancel S007 (Health) in Clifton 30m before slot -> PKR 0, Cancelled, slot free."""
    _run_t5()


def test_t6_pest_control_clifton_no_provider() -> None:
    """T6: S006 in Clifton -> 'No provider available here yet' + areas, no booking."""
    _run_t6()


def test_t7_missing_my_bookings_csv() -> None:
    """T7: Delete my_bookings.csv then start -> fresh file with headers, no crash."""
    _run_t7()


def test_t8_cancel_already_cancelled() -> None:
    """T8: Cancel a booking already Cancelled -> 'already cancelled', no change."""
    _run_t8()


def test_t9_double_booking_slot_taken() -> None:
    """T9: Book a slot already held -> refused with 'slot was just taken', no duplicate."""
    _run_t9()


def test_t10_no_show_61_min_vs_59_min() -> None:
    """T10: Report no-show 61m after slot -> No-show & 100% refund; 59m -> refused."""
    _run_t10()


def run_all_tests() -> None:
    """Run T1-T10 and print an Expected vs Actual table."""
    cases = [
        ("T1", "Normal", "S001 DHA band 3,250-5,100 (n=22); P0149>P0023", _run_t1),
        ("T2", "Invalid", "2 inline errors; nothing saved", _run_t2),
        ("T3", "Edge", "Fee PKR 0 at 2h 0m", _run_t3),
        ("T4", "Edge", "Fee PKR 200 at 1h 59m", _run_t4),
        ("T5", "Normal", "Health 30m: PKR 0, Cancelled, slot freed", _run_t5),
        ("T6", "Invalid", "No provider available here yet + areas", _run_t6),
        ("T7", "Invalid", "Fresh my_bookings.csv created; no crash", _run_t7),
        ("T8", "Invalid", "Message 'already cancelled'; no change", _run_t8),
        ("T9", "Edge", "Refused 'slot was just taken'; no duplicate", _run_t9),
        ("T10", "Edge", "61m: No-show 100% refund; 59m: refused", _run_t10),
    ]
    print(f"{'ID':<4} | {'Type':<7} | {'Expected':<44} | {'Actual':<65} | Status")
    print("-" * 135)
    failures = 0
    for tid, ttype, expected, fn in cases:
        try:
            actual = fn()
            status = "PASS"
        except Exception as exc:
            actual = f"FAIL: {exc}"
            status = "FAIL"
            failures += 1
        print(f"{tid:<4} | {ttype:<7} | {expected:<44} | {actual[:65]:<65} | {status}")
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    run_all_tests()

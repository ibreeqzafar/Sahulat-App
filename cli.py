"""Text-menu CLI fallback for Sahulat Booking Planner (Data Pack SRD v1.0)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import config
import logic
import storage

MENU_TEXT = """
=== Sahulat Booking Planner (CLI) ===
1. Estimate
2. Add booking
3. View bookings
4. Cancel booking
5. Export report
6. Exit
"""


def _check_required_files(datapack: dict[str, Any], keys: tuple[str, ...]) -> bool:
    """Print ER-9 message and return False if any required Data Pack file failed to load."""
    missing = [datapack["errors"][k] for k in keys if k in datapack["errors"]]
    if missing:
        print("\nCannot run this action due to Data Pack issue(s):")
        for msg in missing:
            print(f"  - {msg}")
        return False
    return True


def _prompt_service(services: list[dict[str, Any]]) -> str:
    """Display services grouped by category and return chosen service_id."""
    grouped = logic.get_services_by_category(services)
    ordered: list[dict[str, Any]] = []
    print("\nAvailable Services:")
    for cat, items in grouped.items():
        print(f"  [{cat}]")
        for svc in items:
            ordered.append(svc)
            rng = logic.format_pkr_range(svc["min_price_pkr"], svc["max_price_pkr"])
            print(f"    {len(ordered):>2}. [{svc['service_id']}] {svc['name']} ({rng})")

    choice = input("Select service number or ID (e.g. 1 or S001): ").strip()
    if choice.isdigit():
        idx = int(choice) - 1
        return ordered[idx]["service_id"] if 0 <= idx < len(ordered) else "INVALID"
    return choice


def _prompt_area(providers: list[dict[str, Any]], past_bookings: list[dict[str, Any]]) -> str:
    """List the 12 Karachi areas and return the chosen area."""
    areas = logic.get_all_areas(providers, past_bookings)
    print("\nKarachi Areas:")
    for idx, name in enumerate(areas, start=1):
        print(f"  {idx:>2}. {name}")
    choice = input("Select area number or type area name: ").strip()
    if choice.isdigit():
        idx = int(choice) - 1
        if 0 <= idx < len(areas):
            return areas[idx]
    return choice


def _print_estimate(est: dict[str, Any]) -> None:
    """Print catalogue range, typical band, sample count, and FAQ note."""
    print("\n--- Price Estimate ---")
    print(f"Service        : {est['service_name']} ({est['category']})")
    print(f"Area           : {est['area']}")
    print(f"Catalogue range: {est['formatted_range']}")
    print(f"Typical median : {logic.format_pkr(est['typical_median'])}")
    print(f"Typical band   : {est['formatted_typical_band']} (from {est['sample_count']} past bookings)")
    if est["used_all_areas_fallback"]:
        print("Note           : Based on all areas (fewer than 5 matching rows in this area).")
    print(f"Policy note    : {est['note']}")


def handle_estimate(datapack: dict[str, Any]) -> None:
    """Menu 1: Estimate service price range and typical band."""
    if not _check_required_files(datapack, ("services", "providers", "past_bookings")):
        return
    sid = _prompt_service(datapack["services"])
    area = _prompt_area(datapack["providers"], datapack["past_bookings"])
    try:
        est = logic.calculate_estimate(sid, area, datapack["services"], datapack["past_bookings"])
        _print_estimate(est)
    except logic.ValidationError as exc:
        print(f"\nEstimate error: {exc.message}")


def _prompt_provider_and_slot(
    sid: str, area: str, datapack: dict[str, Any], my_bookings: list[dict[str, Any]], now: datetime
) -> tuple[str, str, str] | None:
    """Pick matching provider and free slot, handling ER-4 and ER-5 cleanly."""
    matches = logic.find_matching_providers(sid, area, datapack["providers"])
    if not matches:
        alt = ", ".join(logic.get_areas_with_providers(sid, datapack["providers"]))
        print(f"\nNo provider available here yet. Areas with providers: {alt}")
        return None

    print("\nMatching Providers (sorted by rating):")
    for idx, p in enumerate(matches, start=1):
        badge = "Verified" if p["verified"] else "Standard"
        print(f"  {idx}. [{p['provider_id']}] {p['name']} | {p['rating']:.2f}★ | {p['years_experience']} yrs | {badge}")

    p_choice = input("Choose provider number: ").strip()
    if not p_choice.isdigit() or not (1 <= int(p_choice) <= len(matches)):
        print("Invalid provider choice.")
        return None
    provider = matches[int(p_choice) - 1]

    slots = logic.get_free_slots_for_provider(provider["provider_id"], datapack["availability"], my_bookings, now=now)
    if not slots:
        print("\nThis provider has no free slots left. Please try another provider or area.")
        return None

    print("\nAvailable Slots:")
    for idx, s in enumerate(slots[:15], start=1):
        print(f"  {idx:>2}. {s['date']} at {s['slot']}")
    s_choice = input("Choose slot number: ").strip()
    if not s_choice.isdigit() or not (1 <= int(s_choice) <= min(15, len(slots))):
        print("Invalid slot choice.")
        return None
    chosen_slot = slots[int(s_choice) - 1]
    return provider["provider_id"], chosen_slot["date"], chosen_slot["slot"]


def _prompt_customer_details(customers: list[dict[str, Any]]) -> tuple[str, str, str]:
    """Allow optional customers.csv search (FR-31) or manual entry."""
    lookup = input("\nSearch existing customer by ID/name/phone (Enter to type manually): ").strip()
    if lookup and customers:
        hits = logic.search_customers(customers, lookup)
        for idx, c in enumerate(hits[:5], start=1):
            print(f"  {idx}. [{c['customer_id']}] {c['name']} | {logic.mask_phone(c['phone'])} | {c['preferred_language']}")
        if hits:
            pick = input("Choose customer number (or Enter to type manually): ").strip()
            if pick.isdigit() and 1 <= int(pick) <= min(5, len(hits)):
                c = hits[int(pick) - 1]
                return c["customer_id"], c["name"], c["phone"]
    name = input("Customer name (letters and spaces only): ").strip()
    phone = input("Mobile number (e.g. 0300-1234567): ").strip()
    return "NEW", name, phone


def handle_add_booking(datapack: dict[str, Any], my_bookings: list[dict[str, Any]]) -> None:
    """Menu 2: Estimate, select provider and slot, collect customer & payment, save."""
    if not _check_required_files(datapack, ("services", "providers", "availability", "past_bookings")):
        return
    sid = _prompt_service(datapack["services"])
    area = _prompt_area(datapack["providers"], datapack["past_bookings"])
    try:
        est = logic.calculate_estimate(sid, area, datapack["services"], datapack["past_bookings"])
        _print_estimate(est)
    except logic.ValidationError as exc:
        print(f"\nError: {exc.message}")
        return

    now = datetime.now()
    picked = _prompt_provider_and_slot(sid, area, datapack, my_bookings, now)
    if picked is None:
        return
    provider_id, sched_date, slot_time = picked
    cust_id, name, phone = _prompt_customer_details(datapack["customers"])

    print("\nPayment Methods:", ", ".join(f"{i+1}.{m}" for i, m in enumerate(config.PAYMENT_METHODS)))
    pm_in = input("Choose payment method number (default 6 Cash on Service): ").strip()
    pm_idx = int(pm_in) - 1 if pm_in.isdigit() and 1 <= int(pm_in) <= len(config.PAYMENT_METHODS) else 5
    payment = config.PAYMENT_METHODS[pm_idx]
    notes = input("Optional notes (Enter to skip): ").strip()

    try:
        record = logic.create_booking(
            my_bookings, name, phone, area, sid, provider_id, sched_date, slot_time, payment,
            datapack["services"], datapack["providers"], datapack["availability"],
            customer_id=cust_id, notes=notes, now=now,
        )
        my_bookings.append(record)
        storage.save_my_bookings(my_bookings)
        print(f"\nBooking confirmed! ID: {record['booking_id']} | Range: {est['formatted_range']}")
    except (logic.ValidationError, storage.StorageError) as exc:
        print(f"\nBooking not saved: {exc}")


def handle_view_bookings(my_bookings: list[dict[str, Any]]) -> None:
    """Menu 3: Search/filter bookings and update status or record final quote."""
    if not my_bookings:
        print("\nNo bookings yet. Book your first service.")
        return
    query = input("\nSearch ID, name, or phone (Enter for all): ").strip()
    status = input("Filter status [All / Pending / In Progress / Completed / Cancelled / No-show]: ").strip() or "All"
    filtered = logic.filter_bookings(my_bookings, query=query, status=status)
    if not filtered:
        print("\nNo matching bookings found.")
        return

    print("\nID      | Customer         | Phone         | Service | Prov  | Date       | Slot  | Status")
    print("-" * 96)
    for b in filtered:
        print(
            f"{b['booking_id']:<7} | {b['customer_name'][:16]:<16} | {logic.mask_phone(b['phone']):<13} | "
            f"{b['service_id']:<7} | {b['provider_id']:<5} | {b['scheduled_for']:<10} | {b['slot']:<5} | {b['status']}"
        )

    bid = input("\nEnter Booking ID to update status/quote/no-show (or Enter to return): ").strip()
    if not bid:
        return
    action = input("Action [1=In Progress, 2=Completed, 3=Record Quote, 4=Report No-show]: ").strip()
    try:
        if action == "1":
            logic.update_booking_status(my_bookings, bid, config.STATUS_IN_PROGRESS)
        elif action == "2":
            logic.update_booking_status(my_bookings, bid, config.STATUS_COMPLETED)
        elif action == "3":
            res = logic.record_final_quote(my_bookings, bid, input("Final quote (PKR): ").strip())
            if res["outside_range"]:
                print("Warning: Provider quote is outside the shown catalogue range.")
        elif action == "4":
            logic.report_no_show(my_bookings, bid)
            print("Marked No-show with 100% refund.")
        else:
            print("No change made.")
            return
        storage.save_my_bookings(my_bookings)
        print("Booking updated and saved.")
    except (logic.ValidationError, storage.StorageError) as exc:
        print(f"Error: {exc}")


def handle_cancel_booking(datapack: dict[str, Any], my_bookings: list[dict[str, Any]]) -> None:
    """Menu 4: Preview 2-hour cancellation fee, confirm, and free the slot."""
    if not _check_required_files(datapack, ("services",)):
        return
    if not my_bookings:
        print("\nNo bookings available.")
        return
    bid = input("\nEnter Booking ID to cancel (e.g. B900001): ").strip()
    booking = logic.find_booking_by_id(my_bookings, bid)
    now_str = input("Optional test clock (YYYY-MM-DD HH:MM, Enter for system time): ").strip()
    try:
        ref_now = datetime.strptime(now_str, "%Y-%m-%d %H:%M") if now_str else datetime.now()
        fee_info = logic.calculate_cancellation_fee(booking, datapack["services"], now=ref_now)
    except (ValueError, logic.ValidationError) as exc:
        print(f"Cannot cancel: {exc}")
        return

    print(f"\nTime until slot: {fee_info['hours_left_text']}")
    print(f"Policy rule    : {fee_info['rule']}")
    print(f"Fee            : {logic.format_pkr(fee_info['fee_pkr'])}")
    reason = input("Reason (optional): ").strip()
    if input("Confirm cancellation? (y/n): ").strip().lower() != "y":
        print("Booking kept as Pending.")
        return

    try:
        logic.cancel_booking(my_bookings, bid, datapack["services"], now=ref_now, reason=reason)
        storage.save_my_bookings(my_bookings)
        print("Booking cancelled and slot returned to availability.")
    except (logic.ValidationError, storage.StorageError) as exc:
        print(f"Error: {exc}")


def handle_export_report(datapack: dict[str, Any], my_bookings: list[dict[str, Any]]) -> None:
    """Menu 5: Build and export the per-service summary CSV."""
    if not _check_required_files(datapack, ("services",)):
        return
    rows = logic.build_summary_report(my_bookings, datapack["services"])
    try:
        out_path = storage.export_summary_report(rows)
        print(f"\nSummary report exported to: {out_path}")
    except storage.StorageError as exc:
        print(f"\nExport error: {exc}")


def _read_menu_choice() -> int | None:
    """Read menu choice safely, re-prompting on non-numeric input (ER-14)."""
    raw = input("Choose an option (1-6): ").strip()
    if not raw.isdigit() or not (1 <= int(raw) <= 6):
        print("Please enter a valid number from 1 to 6.")
        return None
    return int(raw)


def main() -> None:
    """Load Data Pack and my_bookings.csv safely, then run the CLI loop."""
    datapack = storage.load_all_datapack()
    for msg in datapack["errors"].values():
        print(f"Warning: {msg}")
    try:
        my_bookings, csv_warn = storage.load_my_bookings()
    except storage.StorageError as exc:
        print(f"Storage error: {exc}")
        return
    if csv_warn:
        print(f"Warning: {csv_warn}")

    while True:
        try:
            print(MENU_TEXT)
            choice = _read_menu_choice()
            if choice == 1:
                handle_estimate(datapack)
            elif choice == 2:
                handle_add_booking(datapack, my_bookings)
            elif choice == 3:
                handle_view_bookings(my_bookings)
            elif choice == 4:
                handle_cancel_booking(datapack, my_bookings)
            elif choice == 5:
                handle_export_report(datapack, my_bookings)
            elif choice == 6:
                print("Khuda Hafiz!")
                break
        except (KeyboardInterrupt, EOFError):
            print("\nExiting Sahulat Booking Planner.")
            break
        except Exception as exc:
            storage.log_unexpected_error(exc, "cli loop")
            print("Something went wrong; details saved to app.log.")


if __name__ == "__main__":
    main()

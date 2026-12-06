"""Bilingual UI dictionary (English and Roman Urdu) including all 17 service names."""

from __future__ import annotations

from typing import Any

LANG_EN = "en"
LANG_UR = "ur"

LANGUAGE_OPTIONS = {
    LANG_EN: "English",
    LANG_UR: "Roman Urdu",
}

# FR-14: Roman Urdu display names and icons for the 17 Data Pack services.
SERVICE_ROMAN_URDU: dict[str, str] = {
    "S001": "AC ki Marammat (AC Repair)",
    "S002": "Electrician",
    "S003": "Plumber",
    "S004": "Ghar ki Mukammal Safai",
    "S005": "Carpenter / Barhai",
    "S006": "Keere Makore Marne (Pest Control)",
    "S007": "General Doctor (GP Consultation)",
    "S008": "Ghar par Lab Test",
    "S009": "Physiotherapy Session",
    "S010": "Daanton ka Check-up",
    "S011": "Bijli ka Bill",
    "S012": "Mobile Balance / Top-up",
    "S013": "Internet Bill",
    "S014": "Gas ka Bill",
    "S015": "Ghar par Math Tutor",
    "S016": "Quran Tutor",
    "S017": "Coding Class",
}

SERVICE_ICONS: dict[str, str] = {
    "S001": "❄️",
    "S002": "⚡",
    "S003": "🔧",
    "S004": "🧹",
    "S005": "🪚",
    "S006": "🐜",
    "S007": "🩺",
    "S008": "🧪",
    "S009": "🦴",
    "S010": "🦷",
    "S011": "💡",
    "S012": "📱",
    "S013": "🌐",
    "S014": "🔥",
    "S015": "📐",
    "S016": "📖",
    "S017": "💻",
}

CATEGORY_URDU: dict[str, str] = {
    "Home Services": "Gharailu Services",
    "Health": "Sehat (Health)",
    "Bills & Top-ups": "Bills aur Top-ups",
    "Education": "Taleem (Education)",
}

LABELS: dict[str, dict[str, str]] = {
    "app_title": {LANG_EN: "Sahulat Booking Planner", LANG_UR: "Sahulat Booking Planner"},
    "app_tagline": {
        LANG_EN: "Data-backed PKR price bands, verified Karachi providers, and clear 2-hour cancellation rules.",
        LANG_UR: "Sahulat Data Pack par mabni PKR qeemat, tasdeeq shuda providers aur saaf 2-ghante cancellation qanoon.",
    },
    "language_label": {LANG_EN: "Language / Zaban", LANG_UR: "Zaban / Language"},
    "nav_title": {LANG_EN: "Navigation", LANG_UR: "Menu"},
    "demo_clock_title": {LANG_EN: "Demo Clock (Testing)", LANG_UR: "Demo Ghari (Testing)"},
    "demo_clock_toggle": {LANG_EN: "Override current time", LANG_UR: "Waqt tabdeel karein"},
    "page_home": {LANG_EN: "Home / Dashboard", LANG_UR: "Home / Dashboard"},
    "page_book": {LANG_EN: "Estimate & Book", LANG_UR: "Andaza aur Booking"},
    "page_bookings": {LANG_EN: "My Bookings", LANG_UR: "Meri Bookings"},
    "page_cancel": {LANG_EN: "Cancel Booking", LANG_UR: "Booking Cancel Karein"},
    "page_reports": {LANG_EN: "Reports & Export", LANG_UR: "Reports aur Export"},
    "book_cta": {LANG_EN: "Book a service", LANG_UR: "Service book karein"},
    "metric_total": {LANG_EN: "Total Bookings", LANG_UR: "Kul Bookings"},
    "metric_pending": {LANG_EN: "Pending", LANG_UR: "Pending"},
    "metric_in_progress": {LANG_EN: "In Progress", LANG_UR: "Jari Hain"},
    "metric_completed": {LANG_EN: "Completed", LANG_UR: "Mukammal"},
    "metric_cancelled": {LANG_EN: "Cancelled", LANG_UR: "Cancel Shuda"},
    "metric_cancel_fees": {LANG_EN: "Cancellation Fees", LANG_UR: "Cancellation Fees"},
    "metric_fees": {LANG_EN: "Fees Collected (Completed)", LANG_UR: "Jama Shuda Raqam (Completed)"},
    "chart_by_service": {LANG_EN: "Bookings per Service", LANG_UR: "Har Service ki Bookings"},
    "chart_by_status": {LANG_EN: "Bookings by Status", LANG_UR: "Status ke Lehaz se Bookings"},
    "choose_service": {LANG_EN: "1. Choose a Service", LANG_UR: "1. Service Chunein"},
    "choose_area": {LANG_EN: "2. Area & Live Estimate", LANG_UR: "2. Ilaqa aur Qeemat ka Andaza"},
    "choose_provider_slot": {LANG_EN: "3. Pick Provider & Free Slot", LANG_UR: "3. Provider aur Free Waqt Chunein"},
    "customer_details": {LANG_EN: "4. Customer & Payment Details", LANG_UR: "4. Gahak aur Payment ki Tafseel"},
    "catalogue_range": {LANG_EN: "Catalogue Price Range", LANG_UR: "Catalogue Qeemat ki Range"},
    "typical_band": {LANG_EN: "Typical Band (Middle 50%)", LANG_UR: "Aam Qeemat (Darmiyani 50%)"},
    "typical_median": {LANG_EN: "Typical Median", LANG_UR: "Aam Darmiyani Qeemat"},
    "past_bookings_used": {LANG_EN: "Past bookings used", LANG_UR: "Pichli bookings"},
    "all_areas_fallback": {LANG_EN: "Based on all areas (fewer than 5 matches in this area)", LANG_UR: "Tamam ilaqon ki bunyad par (is ilaqa mein 5 se kam bookings)"},
    "faq_note": {
        LANG_EN: "This is a price range. The provider confirms the final quote before starting.",
        LANG_UR: "Yeh qeemat ki range hai. Provider kaam shuru karne se pehle hatmi quote confirm karega.",
    },
    "field_area": {LANG_EN: "Karachi Area", LANG_UR: "Karachi ka Ilaqa"},
    "customer_lookup": {LANG_EN: "Optional: Search existing customer (ID, name, or phone)", LANG_UR: "Ikhtiyari: Purana gahak talash karein (ID, naam, ya phone)"},
    "field_name": {LANG_EN: "Customer Name", LANG_UR: "Gahak ka Naam"},
    "field_name_placeholder": {LANG_EN: "e.g. Ayesha Khan", LANG_UR: "maslan Ayesha Khan"},
    "field_phone": {LANG_EN: "Mobile Number", LANG_UR: "Mobile Number"},
    "field_phone_placeholder": {LANG_EN: "e.g. 0300-1234567", LANG_UR: "maslan 0300-1234567"},
    "field_payment": {LANG_EN: "Payment Method", LANG_UR: "Payment ka Tareeqa"},
    "field_notes": {LANG_EN: "Notes (Optional)", LANG_UR: "Hidayat / Notes (Ikhtiyari)"},
    "field_notes_placeholder": {LANG_EN: "House/flat number or landmark (max 200 chars)", LANG_UR: "Ghar number ya qareebi nishani (zyada se zyada 200 huroof)"},
    "btn_confirm_booking": {LANG_EN: "Confirm booking", LANG_UR: "Booking confirm karein"},
    "booking_success": {LANG_EN: "Booking confirmed!", LANG_UR: "Booking confirm ho gayi!"},
    "empty_bookings": {LANG_EN: "No bookings yet. Book your first service.", LANG_UR: "Abhi koi booking nahi hai. Apni pehli service book karein."},
    "search_label": {LANG_EN: "Search (Booking ID, Name, or Phone)", LANG_UR: "Talash Karein (ID, Naam, ya Phone)"},
    "filter_status": {LANG_EN: "Filter by Status", LANG_UR: "Status ke Mutabiq"},
    "filter_service": {LANG_EN: "Filter by Service", LANG_UR: "Service ke Mutabiq"},
    "details_heading": {LANG_EN: "Booking Actions (Status, Final Quote, Reschedule, No-show)", LANG_UR: "Booking ke Amal (Status, Quote, Reschedule, No-show)"},
    "select_booking": {LANG_EN: "Select a Booking", LANG_UR: "Booking Chunein"},
    "policy_heading": {LANG_EN: "Cancellation & Refund Policy", LANG_UR: "Cancellation aur Refund Policy"},
    "cancel_reason": {LANG_EN: "Cancellation Reason (Optional)", LANG_UR: "Cancel Karne ki Wajah (Ikhtiyari)"},
    "btn_keep_booking": {LANG_EN: "Keep booking", LANG_UR: "Booking barqarar rakhein"},
    "btn_confirm_cancel": {LANG_EN: "Confirm cancellation", LANG_UR: "Cancel confirm karein"},
    "btn_final_cancel": {LANG_EN: "Yes, cancel this booking now", LANG_UR: "Ji haan, abhi cancel karein"},
    "cancel_confirm_prompt": {LANG_EN: "Confirm again to cancel and return this slot to availability.", LANG_UR: "Dobara tasdeeq karein taake booking cancel ho aur slot dobara khul jaye."},
    "cancel_success": {LANG_EN: "Booking cancelled and slot returned to availability.", LANG_UR: "Booking cancel ho gayi aur slot dobara khul gaya."},
    "export_summary_btn": {LANG_EN: "Export summary report", LANG_UR: "Summary report download karein"},
    "export_all_btn": {LANG_EN: "Export all bookings", LANG_UR: "Tamam bookings download karein"},
    "reports_summary_heading": {LANG_EN: "Per-Service Summary Table", LANG_UR: "Har Service ki Summary Table"},
    "status_Pending": {LANG_EN: "Pending", LANG_UR: "Pending"},
    "status_In Progress": {LANG_EN: "In Progress", LANG_UR: "Jari Hai"},
    "status_Completed": {LANG_EN: "Completed", LANG_UR: "Mukammal"},
    "status_Cancelled": {LANG_EN: "Cancelled", LANG_UR: "Cancel"},
    "status_No-show": {LANG_EN: "No-show", LANG_UR: "No-show"},
}


def t(key: str, lang: str = LANG_EN) -> str:
    """Return localized label text for key in English or Roman Urdu."""
    entry = LABELS.get(key, {})
    return entry.get(lang, entry.get(LANG_EN, key))


def service_label(service: dict[str, Any], lang: str = LANG_EN) -> str:
    """Return localized service name (Roman Urdu from labels.py per FR-14)."""
    sid = str(service.get("service_id", "")).upper()
    if lang == LANG_UR:
        return SERVICE_ROMAN_URDU.get(sid, str(service.get("name", "")))
    return str(service.get("name", ""))


def category_label(category: str, lang: str = LANG_EN) -> str:
    """Return localized category name."""
    if lang == LANG_UR:
        return CATEGORY_URDU.get(category, category)
    return category


def service_icon(service_id: str) -> str:
    """Return emoji icon for a service_id."""
    return SERVICE_ICONS.get(str(service_id).upper(), "🛠️")

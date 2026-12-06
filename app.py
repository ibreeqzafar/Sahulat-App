"""Streamlit web interface for Sahulat Booking Planner (Data Pack SRD v1.0)."""

from __future__ import annotations

import csv
from datetime import date, datetime, time
from html import escape
import io
from typing import Any

import matplotlib.pyplot as plt
import streamlit as st

try:
    import pandas as pd
except Exception:  # Windows Application Control may block pandas C-extensions.
    pd = None

import config
import labels
from labels import category_label, service_icon, service_label, t
import logic
import storage

# --- Visual Identity Constants (SRD Section 6.2) ---
COLOR_PRIMARY = "#0F766E"
COLOR_ACCENT = "#F59E0B"
COLOR_SLATE = "#0F172A"
COLOR_BODY = "#475569"
STATUS_COLORS = {
    config.STATUS_PENDING: "#64748B",
    config.STATUS_IN_PROGRESS: "#2563EB",
    config.STATUS_COMPLETED: "#16A34A",
    config.STATUS_CANCELLED: "#DC2626",
    config.STATUS_NOSHOW: "#EA580C",
}
PAGE_KEYS = ("home", "book", "bookings", "cancel", "reports")


def inject_custom_css() -> None:
    """Apply SRD Section 6.2 fonts, cards, range bar, and status badge CSS."""
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
        html, body, [class*="css"] {{ font-family: 'Inter', sans-serif; color: {COLOR_BODY}; }}
        h1, h2, h3, h4 {{ color: {COLOR_SLATE}; }}
        .sahulat-hero {{
            background: linear-gradient(135deg, {COLOR_PRIMARY} 0%, #115E59 100%);
            color: #FFFFFF; padding: 1.4rem 1.7rem; border-radius: 12px;
            box-shadow: 0 4px 14px rgba(15, 118, 110, 0.18); margin-bottom: 1rem;
        }}
        .sahulat-hero h2 {{ color: #FFFFFF; margin: 0 0 0.3rem 0; }}
        .sahulat-hero p {{ color: #CCFBF1; margin: 0; }}
        .sahulat-card {{
            background: #FFFFFF; border-radius: 12px; padding: 1.1rem 1.25rem;
            box-shadow: 0 2px 10px rgba(15, 23, 42, 0.06); border: 1px solid #E2E8F0;
            margin-bottom: 0.9rem;
        }}
        .metric-tile {{
            background: #FFFFFF; border-radius: 12px; padding: 1rem 1.1rem;
            border-left: 4px solid {COLOR_PRIMARY}; box-shadow: 0 2px 8px rgba(15, 23, 42, 0.05);
        }}
        .metric-label {{ font-size: 0.82rem; color: {COLOR_BODY}; font-weight: 500; }}
        .metric-value {{ font-size: 1.35rem; color: {COLOR_SLATE}; font-weight: 700; margin-top: 0.25rem; }}
        .price-amount {{ font-size: 1.8rem; font-weight: 700; color: {COLOR_ACCENT}; margin: 0.25rem 0; }}
        .range-track {{ position: relative; height: 12px; background: #E2E8F0; border-radius: 999px; margin: 0.6rem 0; }}
        .range-band {{ position: absolute; height: 12px; background: {COLOR_PRIMARY}; border-radius: 999px; }}
        .range-med {{ position: absolute; width: 4px; height: 18px; top: -3px; background: {COLOR_ACCENT}; border-radius: 2px; }}
        .inline-error {{ color: #DC2626; font-size: 0.84rem; margin-top: -0.35rem; margin-bottom: 0.45rem; }}
        .badge {{ display: inline-block; padding: 0.2rem 0.65rem; border-radius: 999px; color: #FFFFFF; font-size: 0.78rem; font-weight: 600; }}
        .verified-pill {{ background: #DCFCE7; color: #166534; padding: 0.12rem 0.5rem; border-radius: 999px; font-size: 0.75rem; font-weight: 600; }}
        .table-wrap {{ overflow-x: auto; background: #FFFFFF; border-radius: 12px; padding: 0.5rem;
            box-shadow: 0 2px 10px rgba(15, 23, 42, 0.05); border: 1px solid #E2E8F0; }}
        table.sahulat-table {{ width: 100%; border-collapse: collapse; font-size: 0.88rem; }}
        table.sahulat-table th {{ text-align: left; padding: 0.6rem; border-bottom: 2px solid #E2E8F0; color: {COLOR_SLATE}; }}
        table.sahulat-table td {{ padding: 0.55rem 0.6rem; border-bottom: 1px solid #F1F5F9; color: {COLOR_BODY}; }}
        .policy-active {{ background-color: #FEF3C7; font-weight: 600; color: {COLOR_SLATE}; }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def init_session_state(datapack: dict[str, Any]) -> None:
    """Initialize session_state keys so form and clock state persist across reruns (UI-8)."""
    services = datapack["services"]
    areas = logic.get_all_areas(datapack["providers"], datapack["past_bookings"])
    defaults = {
        "lang": labels.LANG_EN,
        "current_page": "home",
        "use_demo_clock": False,
        "demo_date": date(2026, 12, 6),
        "demo_time": time(8, 0),
        "selected_service_id": services[0]["service_id"] if services else "S001",
        "est_area": areas[0] if areas else "DHA",
        "selected_provider_id": "",
        "selected_slot_key": "",
        "cust_id": "NEW",
        "cust_name": "",
        "cust_phone": "",
        "cust_payment": config.PAYMENT_METHODS[-1],
        "cust_notes": "",
        "pending_cancel_id": None,
        "last_booking_msg": "",
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def get_effective_now() -> datetime:
    """Return system datetime or overridden sidebar demo clock datetime (FR-41)."""
    if st.session_state.get("use_demo_clock"):
        return datetime.combine(st.session_state["demo_date"], st.session_state["demo_time"])
    return datetime.now()


def _status_badge(status: str, lang: str) -> str:
    """Render an HTML pill badge for one of the 5 Data Pack statuses."""
    bg = STATUS_COLORS.get(status, COLOR_BODY)
    return f"<span class='badge' style='background:{bg};'>{escape(t(f'status_{status}', lang))}</span>"


def _inline_error(msg: str | None) -> None:
    """Show inline validation error beneath an input field (UI-1)."""
    if msg:
        st.markdown(f"<div class='inline-error'>⚠ {escape(msg)}</div>", unsafe_allow_html=True)


def _require_datapack(datapack: dict[str, Any], keys: tuple[str, ...]) -> bool:
    """Disable only the page needing missing/malformed Data Pack files (ER-9)."""
    missing = [datapack["errors"][k] for k in keys if k in datapack["errors"]]
    if missing:
        for msg in missing:
            st.error(msg)
        return False
    return True


def render_sidebar() -> str:
    """Render Sahulat logo, language toggle, demo clock, and 5-page navigation."""
    with st.sidebar:
        st.markdown(f"<h2 style='color:{COLOR_PRIMARY}; margin-bottom:0.15rem;'>🛠️ Sahulat</h2>", unsafe_allow_html=True)
        st.caption("Booking Planner")
        lang_choice = st.radio(
            t("language_label", st.session_state["lang"]),
            options=list(labels.LANGUAGE_OPTIONS.keys()),
            format_func=lambda code: labels.LANGUAGE_OPTIONS[code],
            horizontal=True,
            key="lang",
        )
        st.divider()
        st.caption(t("nav_title", lang_choice))
        page_labels = {k: t(f"page_{'bookings' if k == 'bookings' else k}", lang_choice) for k in PAGE_KEYS}
        selected = st.radio(
            t("nav_title", lang_choice),
            options=list(PAGE_KEYS),
            format_func=lambda key: page_labels[key],
            label_visibility="collapsed",
            key="current_page",
        )
        st.divider()
        st.caption(t("demo_clock_title", lang_choice))
        st.checkbox(t("demo_clock_toggle", lang_choice), key="use_demo_clock")
        if st.session_state["use_demo_clock"]:
            st.date_input("Demo Date", key="demo_date")
            st.time_input("Demo Time", key="demo_time")
        return selected


def render_charts(my_bookings: list[dict[str, Any]], services: list[dict[str, Any]], lang: str) -> None:
    """Render bookings per service and bookings by status Matplotlib charts (FR-61)."""
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"**{t('chart_by_service', lang)}**")
        report = logic.build_summary_report(my_bookings, services)
        svc_map = {s["service_id"]: service_label(s, lang) for s in services}
        names = [svc_map.get(r["service_id"], r["service_name"]) for r in report]
        counts = [r["total_bookings"] for r in report]
        fig, ax = plt.subplots(figsize=(5.5, 4.2))
        ax.barh(names[::-1], counts[::-1], color=COLOR_PRIMARY)
        ax.xaxis.get_major_locator().set_params(integer=True)
        fig.tight_layout()
        st.pyplot(fig, width="stretch")
        plt.close(fig)

    with c2:
        st.markdown(f"**{t('chart_by_status', lang)}**")
        m = logic.compute_dashboard_metrics(my_bookings)
        vals = [m["pending"], m["in_progress"], m["completed"], m["cancelled"], m["noshow"]]
        colors = [STATUS_COLORS[s] for s in config.VALID_STATUSES]
        fig2, ax2 = plt.subplots(figsize=(5.5, 4.2))
        ax2.bar([t(f"status_{s}", lang) for s in config.VALID_STATUSES], vals, color=colors)
        ax2.yaxis.get_major_locator().set_params(integer=True)
        plt.xticks(rotation=15, ha="right")
        fig2.tight_layout()
        st.pyplot(fig2, width="stretch")
        plt.close(fig2)


def _metric_tile(label: str, value: str) -> None:
    """Render a white dashboard KPI card."""
    st.markdown(
        f"<div class='metric-tile'><div class='metric-label'>{escape(label)}</div>"
        f"<div class='metric-value'>{escape(value)}</div></div>",
        unsafe_allow_html=True,
    )


def _go_to_page(page_key: str) -> None:
    """Update current_page in a callback before sidebar widgets are instantiated."""
    st.session_state["current_page"] = page_key


def _apply_customer_autofill(cust: dict[str, Any]) -> None:
    """Auto-fill customer details and preferred language before widgets render."""
    st.session_state["cust_id"] = cust["customer_id"]
    st.session_state["cust_name"] = cust["name"]
    st.session_state["cust_phone"] = cust["phone"]
    if cust.get("area"):
        st.session_state["est_area"] = cust["area"]
    if "urdu" in cust.get("preferred_language", "").lower():
        st.session_state["lang"] = labels.LANG_UR
    else:
        st.session_state["lang"] = labels.LANG_EN


def render_home_page(my_bookings: list[dict[str, Any]], datapack: dict[str, Any], lang: str) -> None:
    """Page 1: Hero banner, 4 metric tiles, 2 charts, and Book a service CTA."""
    st.markdown(
        f"<div class='sahulat-hero'><h2>{escape(t('app_title', lang))}</h2>"
        f"<p>{escape(t('app_tagline', lang))}</p></div>",
        unsafe_allow_html=True,
    )
    st.button(f"➕ {t('book_cta', lang)}", type="primary", on_click=_go_to_page, args=("book",))

    m = logic.compute_dashboard_metrics(my_bookings)
    collected_text = (
        logic.format_pkr(m["completed_min_pkr"])
        if m["completed_min_pkr"] == m["completed_max_pkr"]
        else logic.format_pkr_range(m["completed_min_pkr"], m["completed_max_pkr"])
    )
    r1 = st.columns(4)
    with r1[0]:
        _metric_tile(t("metric_total", lang), str(m["total_bookings"]))
    with r1[1]:
        _metric_tile(t("metric_pending", lang), str(m["pending"]))
    with r1[2]:
        _metric_tile(t("metric_in_progress", lang), str(m["in_progress"]))
    with r1[3]:
        _metric_tile(t("metric_completed", lang), str(m["completed"]))

    st.write("")
    r2 = st.columns(3)
    with r2[0]:
        _metric_tile(t("metric_cancelled", lang), str(m["cancelled"]))
    with r2[1]:
        _metric_tile(t("metric_cancel_fees", lang), logic.format_pkr(m["total_fees_pkr"]))
    with r2[2]:
        _metric_tile(t("metric_fees", lang), collected_text)

    st.write("")
    if datapack["services"]:
        render_charts(my_bookings, datapack["services"], lang)
    else:
        st.warning(datapack["errors"].get("services", "Services catalogue unavailable."))


def _render_service_picker(services: list[dict[str, Any]], lang: str) -> dict[str, Any]:
    """Render service cards grouped by the 4 Data Pack categories (FR-13)."""
    st.subheader(t("choose_service", lang))
    grouped = logic.get_services_by_category(services)
    for cat, items in grouped.items():
        st.markdown(f"**{escape(category_label(cat, lang))}**")
        cols = st.columns(min(4, max(1, len(items))))
        for idx, svc in enumerate(items):
            with cols[idx % len(cols)]:
                active = st.session_state["selected_service_id"] == svc["service_id"]
                rng = logic.format_pkr_range(svc["min_price_pkr"], svc["max_price_pkr"])
                lbl = f"{service_icon(svc['service_id'])} {service_label(svc, lang)}\n{rng}"
                if st.button(lbl, key=f"svc_{svc['service_id']}", width="stretch", type="primary" if active else "secondary"):
                    st.session_state["selected_service_id"] = svc["service_id"]
                    st.session_state["selected_provider_id"] = ""
                    st.session_state["selected_slot_key"] = ""
                    st.rerun()
    return logic.get_service_by_id(services, st.session_state["selected_service_id"])


def _render_price_card(est: dict[str, Any], lang: str) -> None:
    """Render catalogue range, typical band, range bar (FR-27), and FAQ note (FR-25)."""
    span = max(1, est["max_price_pkr"] - est["min_price_pkr"])
    left_pct = max(0.0, min(100.0, (est["typical_p25"] - est["min_price_pkr"]) / span * 100))
    right_pct = max(left_pct, min(100.0, (est["typical_p75"] - est["min_price_pkr"]) / span * 100))
    med_pct = max(0.0, min(100.0, (est["typical_median"] - est["min_price_pkr"]) / span * 100))
    width_pct = max(4.0, right_pct - left_pct)

    st.markdown("<div class='sahulat-card'>", unsafe_allow_html=True)
    st.markdown(f"**{escape(t('catalogue_range', lang))}**")
    st.markdown(f"<div class='price-amount'>{escape(est['formatted_range'])}</div>", unsafe_allow_html=True)
    st.markdown(
        f"<div class='range-track'><div class='range-band' style='left:{left_pct:.1f}%;width:{width_pct:.1f}%;'></div>"
        f"<div class='range-med' style='left:{med_pct:.1f}%;'></div></div>",
        unsafe_allow_html=True,
    )
    st.markdown(
        f"- **{escape(t('typical_median', lang))}:** {escape(logic.format_pkr(est['typical_median']))}\n"
        f"- **{escape(t('typical_band', lang))}:** {escape(est['formatted_typical_band'])}\n"
        f"- **{escape(t('past_bookings_used', lang))}:** {est['sample_count']}"
    )
    if est["used_all_areas_fallback"]:
        st.info(t("all_areas_fallback", lang))
    st.caption(t("faq_note", lang))
    st.markdown("</div>", unsafe_allow_html=True)


def _render_provider_and_slots(
    service: dict[str, Any], area: str, datapack: dict[str, Any], my_bookings: list[dict[str, Any]], now: datetime, lang: str
) -> tuple[str, str, str] | None:
    """Render sorted matching provider cards and free 7-day slot chips (FR-32, FR-33)."""
    st.subheader(t("choose_provider_slot", lang))
    matches = logic.find_matching_providers(service["service_id"], area, datapack["providers"])
    if not matches:
        alt = ", ".join(logic.get_areas_with_providers(service["service_id"], datapack["providers"]))
        st.error(f"No provider available here yet. Areas with a provider: {alt}")
        return None

    cols = st.columns(min(3, len(matches)))
    for idx, p in enumerate(matches):
        with cols[idx % len(cols)]:
            badge = "✅ Verified" if p["verified"] else "Standard"
            active = st.session_state["selected_provider_id"] == p["provider_id"]
            lbl = f"{p['name']}\n⭐ {p['rating']:.2f} · {p['years_experience']} yrs · {badge}"
            if st.button(lbl, key=f"prv_{p['provider_id']}", width="stretch", type="primary" if active else "secondary"):
                st.session_state["selected_provider_id"] = p["provider_id"]
                st.session_state["selected_slot_key"] = ""
                st.rerun()

    pid = st.session_state["selected_provider_id"]
    if not any(p["provider_id"] == pid for p in matches):
        pid = matches[0]["provider_id"]
        st.session_state["selected_provider_id"] = pid

    slots = logic.get_free_slots_for_provider(pid, datapack["availability"], my_bookings, now=now)
    if not slots:
        st.warning("This provider has no free slots left. Try another provider or area.")
        return None

    slot_keys = [f"{s['date']}|{s['slot']}" for s in slots]
    if st.session_state["selected_slot_key"] not in slot_keys:
        st.session_state["selected_slot_key"] = slot_keys[0]
    chosen_key = st.selectbox(
        "Available Slots",
        options=slot_keys,
        format_func=lambda k: k.replace("|", " at "),
        key="selected_slot_key",
    )
    sched_date, slot_time = chosen_key.split("|")
    return pid, sched_date, slot_time


def _render_customer_form(datapack: dict[str, Any], lang: str) -> dict[str, str]:
    """Render optional customers.csv search auto-fill (FR-31) and customer inputs with inline errors."""
    st.subheader(t("customer_details", lang))
    if datapack["customers"]:
        q = st.text_input(t("customer_lookup", lang), placeholder="e.g. C00001, Areeba, or 0348")
        hits = logic.search_customers(datapack["customers"], q) if q else []
        if hits:
            picked = st.selectbox(
                "Matching Customers",
                options=range(len(hits)),
                format_func=lambda i: f"{hits[i]['customer_id']} — {hits[i]['name']} ({logic.mask_phone(hits[i]['phone'])})",
            )
            st.button(
                "Auto-fill selected customer",
                on_click=_apply_customer_autofill,
                args=(hits[picked],),
            )

    errors: dict[str, str] = {}
    name_val = st.text_input(t("field_name", lang), placeholder=t("field_name_placeholder", lang), key="cust_name")
    try:
        logic.validate_customer_name(name_val)
    except logic.ValidationError as exc:
        errors.update(exc.errors)
    _inline_error(errors.get("customer_name"))

    phone_val = st.text_input(t("field_phone", lang), placeholder=t("field_phone_placeholder", lang), key="cust_phone")
    try:
        logic.validate_phone(phone_val)
    except logic.ValidationError as exc:
        errors.update(exc.errors)
    _inline_error(errors.get("phone"))

    st.selectbox(t("field_payment", lang), list(config.PAYMENT_METHODS), key="cust_payment")
    notes_val = st.text_area(t("field_notes", lang), placeholder=t("field_notes_placeholder", lang), key="cust_notes", height=70)
    try:
        logic.validate_notes(notes_val)
    except logic.ValidationError as exc:
        errors.update(exc.errors)
    _inline_error(errors.get("notes"))
    return errors


def render_book_page(my_bookings: list[dict[str, Any]], datapack: dict[str, Any], lang: str) -> None:
    """Page 2: Estimate & Book workflow powered by the Data Pack."""
    confirm_msg = st.session_state["last_booking_msg"]
    if confirm_msg:
        st.session_state["last_booking_msg"] = ""
        st.success(confirm_msg, icon="✅")
        st.toast(confirm_msg, icon="✅")
    if not _require_datapack(datapack, ("services", "providers", "availability", "past_bookings")):
        return

    service = _render_service_picker(datapack["services"], lang)
    st.subheader(t("choose_area", lang))
    areas = logic.get_all_areas(datapack["providers"], datapack["past_bookings"])
    c_area, c_card = st.columns([1.0, 1.3])
    with c_area:
        area = st.selectbox(t("field_area", lang), areas, key="est_area")
    est = logic.calculate_estimate(service["service_id"], area, datapack["services"], datapack["past_bookings"])
    with c_card:
        _render_price_card(est, lang)

    now = get_effective_now()
    picked = _render_provider_and_slots(service, area, datapack, my_bookings, now, lang)
    errors = _render_customer_form(datapack, lang)

    can_confirm = (picked is not None) and (len(errors) == 0)
    if not can_confirm:
        st.caption("Complete Customer Name & Mobile Number (press Enter or click outside field) and select an available provider slot to enable Confirm booking.")
    if st.button(t("btn_confirm_booking", lang), type="primary", disabled=not can_confirm):
        assert picked is not None
        pid, s_date, s_slot = picked
        try:
            rec = logic.create_booking(
                my_bookings, st.session_state["cust_name"], st.session_state["cust_phone"], area,
                service["service_id"], pid, s_date, s_slot, st.session_state["cust_payment"],
                datapack["services"], datapack["providers"], datapack["availability"],
                customer_id=st.session_state["cust_id"], notes=st.session_state["cust_notes"], now=now,
            )
            my_bookings.append(rec)
            storage.save_my_bookings(my_bookings)
            rng_str = logic.format_pkr_range(rec["est_min_pkr"], rec["est_max_pkr"])
            st.session_state["last_booking_msg"] = (
                f"{t('booking_success', lang)} ID: **{rec['booking_id']}** | "
                f"{service['name']} ({rec['area']}) | {rec['scheduled_for']} at {rec['slot']} | {rng_str}"
            )
            st.rerun()
        except (logic.ValidationError, storage.StorageError) as exc:
            st.error(str(exc))

    if confirm_msg:
        st.success(confirm_msg, icon="✅")


def _render_bookings_table(filtered: list[dict[str, Any]], lang: str) -> None:
    """Render bookings table with masked phone numbers and 5-colour badges."""
    rows_html = []
    for row in filtered:
        rng = logic.format_pkr_range(row["est_min_pkr"], row["est_max_pkr"])
        quote = logic.format_pkr(row["quoted_price_pkr"]) if row["quoted_price_pkr"] != "" else "—"
        rows_html.append(
            f"<tr><td><b>{escape(row['booking_id'])}</b></td><td>{escape(row['customer_name'])}</td>"
            f"<td>{escape(logic.mask_phone(row['phone']))}</td><td>{escape(row['service_id'])}</td>"
            f"<td>{escape(row['provider_id'])}</td><td>{escape(row['area'])}</td>"
            f"<td>{escape(row['scheduled_for'])} {escape(row['slot'])}</td>"
            f"<td>{escape(rng)}</td><td>{escape(quote)}</td><td>{_status_badge(row['status'], lang)}</td></tr>"
        )
    st.markdown(
        "<div class='table-wrap'><table class='sahulat-table'><thead><tr>"
        "<th>ID</th><th>Customer</th><th>Phone</th><th>Service</th><th>Provider</th><th>Area</th>"
        "<th>Slot</th><th>Catalogue Range</th><th>Final Quote</th><th>Status</th></tr></thead><tbody>"
        + "".join(rows_html)
        + "</tbody></table></div>",
        unsafe_allow_html=True,
    )


def render_bookings_page(my_bookings: list[dict[str, Any]], datapack: dict[str, Any], lang: str) -> None:
    """Page 3: Search/filter bookings, status transitions, final quote, reschedule, no-show."""
    st.subheader(t("page_bookings", lang))
    if not my_bookings:
        st.info(t("empty_bookings", lang))
        return

    c1, c2, c3 = st.columns([2, 1, 1])
    query = c1.text_input(t("search_label", lang), placeholder="e.g. B900001 or Ayesha")
    status_f = c2.selectbox(t("filter_status", lang), ["All", *config.VALID_STATUSES])
    svc_ids = ["All"] + [s["service_id"] for s in datapack["services"]]
    svc_names = {"All": "All"} | {s["service_id"]: service_label(s, lang) for s in datapack["services"]}
    svc_f = c3.selectbox(t("filter_service", lang), svc_ids, format_func=lambda sid: svc_names[sid])

    filtered = logic.filter_bookings(my_bookings, query=query, status=status_f, service_id=svc_f)
    if not filtered:
        st.info("No matching bookings found.")
        return
    _render_bookings_table(filtered, lang)

    st.write("")
    st.subheader(t("details_heading", lang))
    bid = st.selectbox(t("select_booking", lang), [b["booking_id"] for b in filtered])
    sel = logic.find_booking_by_id(my_bookings, bid)
    if not sel:
        return

    a1, a2, a3 = st.columns(3)
    if a1.button("Move to In Progress", disabled=sel["status"] != config.STATUS_PENDING):
        try:
            logic.update_booking_status(my_bookings, bid, config.STATUS_IN_PROGRESS)
            storage.save_my_bookings(my_bookings)
            st.rerun()
        except (logic.ValidationError, storage.StorageError) as exc:
            st.error(str(exc))

    if a2.button("Mark Completed", disabled=sel["status"] not in {config.STATUS_PENDING, config.STATUS_IN_PROGRESS}):
        try:
            logic.update_booking_status(my_bookings, bid, config.STATUS_COMPLETED)
            storage.save_my_bookings(my_bookings)
            st.rerun()
        except (logic.ValidationError, storage.StorageError) as exc:
            st.error(str(exc))

    if a3.button("Report No-show (100% refund)", disabled=sel["status"] != config.STATUS_PENDING):
        try:
            logic.report_no_show(my_bookings, bid, now=get_effective_now())
            storage.save_my_bookings(my_bookings)
            st.success("Marked No-show with 100% refund.")
            st.rerun()
        except (logic.ValidationError, storage.StorageError) as exc:
            st.error(str(exc))

    q_col1, q_col2 = st.columns([2, 1])
    quote_val = q_col1.number_input("Provider Confirmed Final Quote (PKR)", min_value=0, step=50, value=int(sel["quoted_price_pkr"] or sel["est_min_pkr"]))
    if q_col2.button("Save Final Quote"):
        try:
            res = logic.record_final_quote(my_bookings, bid, int(quote_val))
            storage.save_my_bookings(my_bookings)
            if res["outside_range"]:
                st.warning("Quote saved, but it is outside the shown catalogue range.")
            else:
                st.success("Final quote saved.")
        except (logic.ValidationError, storage.StorageError) as exc:
            st.error(str(exc))

    if sel["status"] == config.STATUS_PENDING and datapack["availability"]:
        free = logic.get_free_slots_for_provider(sel["provider_id"], datapack["availability"], my_bookings, now=get_effective_now())
        if free:
            opts = [f"{s['date']}|{s['slot']}" for s in free]
            r_col1, r_col2 = st.columns([2, 1])
            new_pick = r_col1.selectbox("Reschedule to free slot (free >= 2h before slot)", opts, format_func=lambda k: k.replace("|", " at "))
            if r_col2.button("Reschedule Slot"):
                nd, ns = new_pick.split("|")
                try:
                    logic.reschedule_booking(my_bookings, bid, nd, ns, datapack["availability"], now=get_effective_now())
                    storage.save_my_bookings(my_bookings)
                    st.success("Rescheduled at PKR 0.")
                    st.rerun()
                except (logic.ValidationError, storage.StorageError) as exc:
                    st.error(str(exc))


def _render_policy_table(active_idx: int | None) -> None:
    """Display Data Pack cancellation policy table with matching row highlighted."""
    tiers = [
        ("2 hours or more before the slot", "PKR 0 (Free)"),
        ("Less than 2 hours before slot — Home Services", "PKR 200"),
        ("Less than 2 hours before slot — Health / Education / Bills", "PKR 0"),
    ]
    rows = []
    for idx, (desc, fee) in enumerate(tiers):
        cls = " class='policy-active'" if idx == active_idx else ""
        rows.append(f"<tr{cls}><td>{escape(desc)}</td><td><b>{escape(fee)}</b></td></tr>")
    st.markdown(
        "<div class='table-wrap'><table class='sahulat-table'><thead><tr>"
        "<th>Situation</th><th>Fee</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table></div>",
        unsafe_allow_html=True,
    )


def render_cancel_page(my_bookings: list[dict[str, Any]], datapack: dict[str, Any], lang: str) -> None:
    """Page 4: Pick Pending booking, show time left, policy highlight, fee, two-step cancel."""
    st.subheader(t("page_cancel", lang))
    if not _require_datapack(datapack, ("services",)):
        return
    if not my_bookings:
        st.info(t("empty_bookings", lang))
        return

    ordered = sorted(my_bookings, key=lambda b: b["status"] != config.STATUS_PENDING)
    labels_map = {b["booking_id"]: f"{b['booking_id']} — {b['customer_name']} ({b['service_id']}, {b['scheduled_for']} {b['slot']}, {b['status']})" for b in ordered}
    chosen_id = st.selectbox(t("select_booking", lang), list(labels_map.keys()), format_func=lambda bid: labels_map[bid])
    booking = logic.find_booking_by_id(my_bookings, chosen_id)
    now = get_effective_now()

    try:
        fee_info = logic.calculate_cancellation_fee(booking, datapack["services"], now=now)
    except logic.ValidationError as exc:
        _render_policy_table(None)
        st.warning(exc.message)
        return

    st.markdown(f"**{t('policy_heading', lang)}**")
    _render_policy_table(fee_info["policy_idx"])
    st.write("")
    st.warning(
        f"Time left: **{fee_info['hours_left_text']}** | Rule: **{fee_info['rule']}** | "
        f"Cancellation fee: **{logic.format_pkr(fee_info['fee_pkr'])}**"
    )
    reason = st.text_input(t("cancel_reason", lang), placeholder="e.g. Plans changed")
    c1, c2 = st.columns(2)
    if c1.button(t("btn_keep_booking", lang), width="stretch"):
        st.session_state["pending_cancel_id"] = None
        st.info("Booking kept as Pending.")
    if c2.button(t("btn_confirm_cancel", lang), type="primary", width="stretch"):
        st.session_state["pending_cancel_id"] = chosen_id

    if st.session_state.get("pending_cancel_id") == chosen_id:
        st.error(t("cancel_confirm_prompt", lang))
        if st.button(t("btn_final_cancel", lang), type="primary"):
            try:
                logic.cancel_booking(my_bookings, chosen_id, datapack["services"], now=now, reason=reason)
                storage.save_my_bookings(my_bookings)
                st.session_state["pending_cancel_id"] = None
                st.success(t("cancel_success", lang))
                st.rerun()
            except (logic.ValidationError, storage.StorageError) as exc:
                st.error(str(exc))


def _rows_to_csv_bytes(rows: list[dict[str, Any]], fieldnames: list[str]) -> bytes:
    """Serialize table rows to UTF-8 CSV bytes without requiring pandas."""
    if pd is not None:
        return pd.DataFrame(rows, columns=fieldnames).to_csv(index=False).encode("utf-8")
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8")


def _render_summary_table(report_rows: list[dict[str, Any]]) -> None:
    """Render per-service summary via st.dataframe when available, else HTML table."""
    if pd is not None:
        st.dataframe(pd.DataFrame(report_rows), width="stretch", hide_index=True)
        return
    if not report_rows:
        return
    cols = list(report_rows[0].keys())
    head = "".join(f"<th>{escape(c)}</th>" for c in cols)
    body = "".join(
        "<tr>" + "".join(f"<td>{escape(str(r.get(c, '')))}</td>" for c in cols) + "</tr>"
        for r in report_rows
    )
    st.markdown(
        f"<div class='table-wrap'><table class='sahulat-table'><thead><tr>{head}</tr></thead>"
        f"<tbody>{body}</tbody></table></div>",
        unsafe_allow_html=True,
    )


def render_reports_page(my_bookings: list[dict[str, Any]], datapack: dict[str, Any], lang: str) -> None:
    """Page 5: Summary table, 2 charts, and CSV download buttons."""
    st.subheader(t("page_reports", lang))
    if not _require_datapack(datapack, ("services",)):
        return
    report_rows = logic.build_summary_report(my_bookings, datapack["services"])
    st.markdown(f"**{t('reports_summary_heading', lang)}**")
    _render_summary_table(report_rows)

    render_charts(my_bookings, datapack["services"], lang)
    st.write("")
    b1, b2 = st.columns(2)
    summary_cols = list(report_rows[0].keys()) if report_rows else []
    if b1.download_button(
        t("export_summary_btn", lang),
        data=_rows_to_csv_bytes(report_rows, summary_cols),
        file_name="sahulat_summary_report.csv",
        mime="text/csv",
        width="stretch",
    ):
        try:
            storage.export_summary_report(report_rows)
        except storage.StorageError as exc:
            st.error(str(exc))

    b2.download_button(
        t("export_all_btn", lang),
        data=_rows_to_csv_bytes(my_bookings, list(config.MY_BOOKINGS_COLUMNS)),
        file_name="my_bookings.csv",
        mime="text/csv",
        width="stretch",
    )


def main() -> None:
    """Configure page, load Data Pack and my_bookings.csv safely, and route."""
    st.set_page_config(page_title="Sahulat Booking Planner", page_icon="🛠️", layout="wide")
    inject_custom_css()

    datapack = storage.load_all_datapack()
    try:
        my_bookings, csv_warn = storage.load_my_bookings()
        if not csv_warn:
            demo_file = config.DATA_DIR / "demo_bookings.csv"
            if demo_file.is_file():
                demo_bookings, _ = storage.load_my_bookings(demo_file)
                existing_ids = {booking["booking_id"] for booking in my_bookings}
                new_examples = [booking for booking in demo_bookings if booking["booking_id"] not in existing_ids]
                if new_examples:
                    my_bookings = my_bookings + new_examples
                    storage.save_my_bookings(my_bookings)
    except storage.StorageError as exc:
        st.error(str(exc))
        return
    except Exception as exc:
        storage.log_unexpected_error(exc, "streamlit startup")
        st.error("Something went wrong loading bookings. Details logged to app.log.")
        return

    if csv_warn:
        st.warning(csv_warn)
    init_session_state(datapack)
    lang = st.session_state["lang"]
    page = render_sidebar()
    demo_count = sum(booking["booking_id"].startswith("DEMO-") for booking in my_bookings)
    if demo_count and page in ("home", "bookings", "reports"):
        if lang == "ur":
            st.info(f"Demo data: {demo_count} namoonay ki bookings totals aur charts mein shamil hain.")
        else:
            st.info(f"Demo data: {demo_count} synthetic bookings are included in totals and charts.")

    try:
        if page == "home":
            render_home_page(my_bookings, datapack, lang)
        elif page == "book":
            render_book_page(my_bookings, datapack, lang)
        elif page == "bookings":
            render_bookings_page(my_bookings, datapack, lang)
        elif page == "cancel":
            render_cancel_page(my_bookings, datapack, lang)
        elif page == "reports":
            render_reports_page(my_bookings, datapack, lang)
    except Exception as exc:
        storage.log_unexpected_error(exc, f"streamlit page={page}")
        st.error("An unexpected error occurred, but your data is safe. Details logged to app.log.")


if __name__ == "__main__":
    main()

# Sahulat Booking Planner

**FemHack 2026 × Sahulat · Track: AI&DS Basic (Python Tool)**

🚀 **Live app:** [Open Sahulat Booking Planner](https://sahulat-booking.streamlit.app/)

Sahulat Booking Planner is a Python application built on the **Sahulat Data Pack** that lets Pakistani households check catalogue PKR ranges and typical past-booking price bands, match with verified Karachi providers, book free 2-hour slots, track bookings, apply the 2-hour cancellation/no-show policy, and export summary CSV reports in **English** and **Roman Urdu**.

---

## Features

The Streamlit app adds any missing synthetic examples from `data/demo_bookings.csv` alongside saved bookings. The dashboard labels the examples as demo data. The 12 historical examples contain no contact details and use dates before the bookable demo slots.

- **17-Service Catalogue & Typical Band (Data Pack):** Reads `data_pack/clean/services.csv` across 4 categories (`Home Services`, `Health`, `Bills & Top-ups`, `Education`) and calculates the **median** and **25th–75th percentile band** (rounded to nearest PKR 50) from 8,073 past bookings in `data_pack/clean/bookings.csv` (falling back to all areas if `< 5` rows match).
- **Provider & Slot Matching:** Lists verified/unverified providers covering the chosen service and area sorted by rating, blocks missing combinations (`ER-4`) with alternative area suggestions, and shows only future unbooked slots from `data_pack/clean/provider_availability.csv`.
- **Customer Lookup & Safe Bookings:** Optionally auto-fills customer details and preferred language from `data_pack/clean/customers.csv`, generates unique `B900001+` IDs, prevents double-booking (`ER-11`), masks phone numbers (`0300-XXX4567`) in tables, and saves to `data/my_bookings.csv` with automatic `my_bookings_backup.csv` backups.
- **2-Hour Cancellation, Reschedule & No-Show Policy:**
  - `>= 2 hours 0 min` before slot: **PKR 0** (free cancellation or free reschedule).
  - `< 2 hours` before slot: **PKR 200** for `Home Services`, **PKR 0** for `Health`, `Education`, and `Bills & Top-ups` (assumed).
  - After slot start: cancellation refused; **60+ minutes** after start allows reporting **No-show (100% refund)**.
  - Includes a **Demo Clock** in the Streamlit sidebar to test 6–12 Dec 2026 slots live.
- **Bilingual UI + CLI Fallback:** Single-dictionary translation in `labels.py` (including all 17 service names in Roman Urdu) shared across Streamlit (`app.py`) and CLI (`cli.py`).

---

## Project Structure

```text
sahulat-booking-planner/
├── app.py                  # Streamlit UI (5 pages, theme, demo clock, charts, downloads)
├── cli.py                  # Text-menu CLI fallback (1 Estimate .. 6 Exit)
├── logic.py                # Price band, provider/slot matching, 2h fee, no-show, validation
├── storage.py              # Read-only Data Pack CSV loaders + safe my_bookings.csv I/O
├── labels.py               # English & Roman Urdu labels + 17 service names
├── config.py               # Paths, 2-hour rule, PKR 200 fee, slot & payment constants
├── data_pack/clean/        # Read-only Sahulat Data Pack CSVs (services, providers, availability, customers, bookings)
├── data/my_bookings.csv    # User bookings (auto-created with headers if missing)
├── exports/                # Generated sahulat_summary_report.csv
├── tests/test_logic.py     # Automated tests T1-T10
├── .streamlit/config.toml  # Deep teal (#0F766E) Streamlit theme
├── requirements.txt
├── README.md
└── docs/                   # Flowchart & test_results.md
```

---

## Setup & How to Run

1. Place the read-only Sahulat Data Pack CSVs inside `data_pack/clean/`:
   - `services.csv`, `providers.csv`, `provider_availability.csv`, `customers.csv`, `bookings.csv`
2. Install Python dependencies (Python 3.10+):
   ```powershell
   python -m pip install -r requirements.txt
   ```
3. Run the automated test suite (`T1`–`T10`):
   ```powershell
   python tests/test_logic.py
   ```
4. Launch the **Streamlit web app**:
   ```powershell
   python -m streamlit run app.py
   ```
5. Or launch the **CLI fallback**:
   ```powershell
   python cli.py
   ```

---

## Documented Test Results (`T1`–`T10`)

See [docs/test_results.md](docs/test_results.md) or run `python tests/test_logic.py` / `python -m pytest -v`.

| ID | Type | Input | Expected Result | Actual Result | Pass/Fail |
|---|---|---|---|---|---|
| T1 | Normal | AC Repair (`S001`) in `DHA` | Range `PKR 2,500 – PKR 6,000`; median `PKR 4,000`, band `PKR 3,250 – PKR 5,100` (`22` rows); `P0149` > `P0023` | Range `PKR 2,500 – PKR 6,000`, median `PKR 4,000`, band `PKR 3,250 – PKR 5,100` (`n=22`), `P0149 > P0023` | PASS |
| T2 | Invalid | Empty name and phone `12345` | Two inline errors; nothing saved | 2 inline errors (`customer_name`, `phone`); 0 saved | PASS |
| T3 | Edge | Cancel `S001` exactly `2h 0m` before slot | Fee `PKR 0` | Fee `PKR 0`; status `Cancelled` | PASS |
| T4 | Edge | Cancel `S001` `1h 59m` before slot | Fee `PKR 200` | Fee `PKR 200`; status `Cancelled` | PASS |
| T5 | Normal | Cancel `S007` (Health) in `Clifton` `30m` before slot | Fee `PKR 0`, status `Cancelled`, slot free again | Fee `PKR 0`; status `Cancelled`; slot free again | PASS |
| T6 | Invalid | Pest Control (`S006`) in `Clifton` | `"No provider available here yet"` + areas; no booking | `"No provider available here yet..."` + 11 areas; 0 saved | PASS |
| T7 | Invalid | Missing `my_bookings.csv` on startup | New file with headers created; no crash | Fresh `my_bookings.csv` created with 20 headers; no crash | PASS |
| T8 | Invalid | Cancel already `Cancelled` booking | Message `"already cancelled"`; no change | Message: `'This booking is already cancelled.'`; no change | PASS |
| T9 | Edge | Book slot already held | Refused with `"slot was just taken"` | Refused: `'This slot was just taken'`; 1 booking | PASS |
| T10 | Edge | Report no-show `61m` vs `59m` after slot | `61m`: `No-show`, `100%` refund; `59m`: refused | `59m` refused; `61m` -> status `No-show`, refund `100%` | PASS |

---

## Program Flowchart

![Sahulat Booking Planner Flowchart](docs/flowchart.png)

```mermaid
flowchart TD
    start(["Start"]) --> load["Load Data Pack CSVs (read-only) and my_bookings.csv (create if missing)"]
    load --> menu{"Main Menu / Sidebar Page"}

    menu -->|"1. Estimate"| est_in["Choose service and Karachi area"]
    est_in --> est_val{"Valid & Data Pack OK?"}
    est_val -->|"No"| est_err["Show error & loop back"] --> est_in
    est_val -->|"Yes"| est_show["Show catalogue range + typical band (25th/50th/75th)"] --> menu

    menu -->|"2. Book"| bk_prov{"Providers found?"}
    bk_prov -->|"No"| bk_alt["Show 'No provider available here yet' + areas"] --> menu
    bk_prov -->|"Yes"| bk_slot["Pick free slot"] --> bk_free{"Slot still free?"}
    bk_free -->|"No"| bk_ref["Refresh slot list"] --> bk_slot
    bk_free -->|"Yes"| bk_cust["Enter/lookup customer & payment"] --> bk_val{"Valid?"}
    bk_val -->|"No"| bk_cust
    bk_val -->|"Yes"| bk_save["Save to data/my_bookings.csv (with backup)"] --> bk_id["Show booking ID (B900001+)"] --> menu

    menu -->|"3. View"| vw_filt["Search & filter bookings"] --> vw_tbl["Show table (masked phones, badges) & actions"] --> menu

    menu -->|"4. Cancel"| cn_sel["Select booking"] --> cn_pend{"Status == Pending?"}
    cn_pend -->|"No"| cn_err["Show clear message"] --> menu
    cn_pend -->|"Yes"| cn_started{"Slot already started?"}
    cn_started -->|"Yes"| cn_ref["Refuse cancel (offer No-show if >= 60m past)"] --> menu
    cn_started -->|"No"| cn_2h{"Hours left >= 2h 0m?"}
    cn_2h -->|"Yes"| cn_zero["Fee = PKR 0"]
    cn_2h -->|"No"| cn_cat["Home Services: PKR 200; others: PKR 0"]
    cn_zero --> cn_ask{"User confirms?"}
    cn_cat --> cn_ask
    cn_ask -->|"No"| menu
    cn_ask -->|"Yes"| cn_save["Set Cancelled, free slot & save CSV"] --> menu

    menu -->|"5. Export"| ex_sum["Build per-service summary"] --> ex_csv["Write CSV & offer download"] --> menu

    menu -->|"6. Exit"| stop(["End"])
```

---

## Known Limitations

- **Bills & Top-ups Late-Fee Assumption:** The Sahulat Data Pack policy FAQ specifies PKR 200 for Home Services and PKR 0 for Health/Education, but does not mention Bills & Top-ups; this app assumes **PKR 0** for Bills & Top-ups.
- **Fixed Data Pack Availability Window:** `provider_availability.csv` covers 6–12 Dec 2026 slots; a sidebar **Demo Clock** is provided so cancellation and no-show rules can be demonstrated regardless of the system date.
- **No Live External Services:** Real payments, user login, live provider messaging, and GPS maps are out of scope.
- **Single-User Local CSV:** `data/my_bookings.csv` is designed for local single-user execution rather than concurrent database traffic.
- **Roman Urdu Spelling:** Standardized spellings are kept in `labels.py` for quick editing.

---

## AI Tools Declaration

- An AI coding assistant (Antigravity / Gemini) was used during development to structure the modular codebase (`config.py`, `storage.py`, `logic.py`, `cli.py`, `labels.py`, `app.py`), draft the automated test suite (`tests/test_logic.py`), and format documentation (`README.md` and Mermaid flowchart) strictly from the updated Sahulat Data Pack SRD.
- All code and test scripts are structured so the author can explain every line during the viva, and no fake or hardcoded outputs are presented as real Data Pack results.

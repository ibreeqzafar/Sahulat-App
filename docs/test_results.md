# Sahulat Booking Planner — Test Results (`T1`–`T10`)

Verified against the real Sahulat Data Pack (`data_pack/clean/*.csv`) using `python tests/test_logic.py` and `python -m pytest -v` (10 passed, 0 failed).

| # | Type | Input | Expected Result | Actual Result | Pass/Fail |
|---|---|---|---|---|---|
| T1 | Normal | AC Repair (`S001`) in `DHA` | Catalogue `PKR 2,500 – PKR 6,000`; median `PKR 4,000`, band `PKR 3,250 – PKR 5,100` (`22` rows); `P0149` (4.48) then `P0023` (3.82) | Range `PKR 2,500 – PKR 6,000`, median `PKR 4,000`, band `PKR 3,250 – PKR 5,100` (`n=22`), `P0149 > P0023` | PASS |
| T2 | Invalid | Empty name and phone `12345` | Two inline errors; nothing saved; app keeps running | 2 inline errors (`customer_name`, `phone`); 0 bookings saved | PASS |
| T3 | Edge | Cancel `S001` booking exactly `2h 0m` before slot | Fee `PKR 0` | Fee `PKR 0`; status `Cancelled` | PASS |
| T4 | Edge | Cancel `S001` booking `1h 59m` before slot | Fee `PKR 200` | Fee `PKR 200`; status `Cancelled` | PASS |
| T5 | Normal | Cancel GP Consultation (`S007`, Health) in `Clifton` `30m` before slot | Fee `PKR 0`, status `Cancelled`, slot free again | Fee `PKR 0`; status `Cancelled`; slot free again | PASS |
| T6 | Invalid | Pest Control (`S006`) in `Clifton` | `"No provider available here yet"` + areas that do have one; no booking | `"No provider available here yet. Try: DHA, FB Area, Gulistan-e-Johar, Gulshan-e-Iqbal, Korangi, Lyari, Malir, Nazimabad, North Nazimabad, PECHS, Saddar"`; 0 saved | PASS |
| T7 | Invalid | Delete `my_bookings.csv`, then start app | New file with headers created; no crash | Fresh `my_bookings.csv` created with 20 headers; no crash | PASS |
| T8 | Invalid | Cancel a booking already `Cancelled` | Message `"already cancelled"`; no change | Message: `'This booking is already cancelled.'`; no change | PASS |
| T9 | Edge | Book a slot another booking already holds | Refused with `"slot was just taken"`; no duplicate | Refused: `'This slot was just taken'`; 1 booking | PASS |
| T10 | Edge | Report no-show `61m` after slot; then `59m` after | `61m`: `No-show`, refund `100%`; `59m`: refused | `59m` refused; `61m` -> status `No-show`, refund `100%` | PASS |

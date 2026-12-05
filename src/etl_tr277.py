#!/usr/bin/env python3
"""
etl_tr277.py — Zero-dependency ETL pipeline for NASA TR R-277
(Middlehurst, Burley, Moore & Welther, 1968: Chronological Catalog of Reported Lunar Events).

Reads the verified 7-column RFC 4180 raw CSV and produces a normalized, ISO 8601,
UTF-8 (no BOM, LF) FAIR tabular CSV using only the Python standard library.

Usage (Termux / Linux / macOS / Windows):
    python etl_tr277.py NASA_TR_R-277_RAW.csv -o NASA_TR_R-277_FAIR.csv
"""

from __future__ import annotations

import argparse
import csv
import datetime
import re
import sys
from pathlib import Path

EXPECTED_HEADER = [
    "No.",
    "Date_and_Time",
    "Feature_or_Location_Duration",
    "Description",
    "Observer",
    "Reference",
    "Notes",
]

OUTPUT_COLUMNS = [
    "id",
    "datetime_start_iso",
    "datetime_end_iso",
    "date_iso",
    "date_end_iso",
    "time_start_iso",
    "time_end_iso",
    "time_scale",
    "time_is_approx",
    "date_precision",
    "datetime_raw",
    "location",
    "duration",
    "description",
    "observer",
    "reference",
    "notes",
    "qa_flag",
]

MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
}

# Multi-date or cross-month entries in the original 1968 catalog
# mapped deterministically to (date_iso, date_end_iso, date_precision, time_start_iso, time_end_iso).
SPECIAL_DATES = {
    18:  ("1783-03-18", "1783-09-10", "ambiguous_or",   "",      ""),
    91:  ("1847-03-18", "1847-03-19", "multiple_dates", "",      ""),
    98:  ("1864-05-15", "1864-10-16", "multiple_dates", "",      ""),
    128: ("1877-05-15", "1877-05-29", "multiple_dates", "20:30", "00:35"),
    178: ("1891-09-17", "1891-09-25", "multiple_dates", "",      ""),
    193: ("1897-10-08", "1897-10-15", "multiple_dates", "",      ""),
    323: ("1954-10-08", "1954-10-10", "multiple_dates", "",      ""),
    537: ("1966-04-30", "1966-05-02", "date_range",     "",      ""),
}


def validate_iso_date(date_str: str) -> None:
    """Validate YYYY-MM-DD calendar date (raises ValueError if invalid)."""
    if len(date_str) == 10:
        datetime.date.fromisoformat(date_str)


def infer_time_scale(notes: str, has_time: bool) -> str:
    """Determine time scale from NASA TR R-277 original footnote text."""
    if not has_time:
        return ""
    low = notes.lower()
    if "probably eastern european or berlin time" in low:
        return "local_probable_berlin"
    if "berlin time" in low:
        return "local_berlin"
    return "UT"


def parse_ampm_time(text: str) -> str:
    """Convert 12-hour am/pm clock string (e.g. '4:25 am') to 24-hour ISO HH:MM."""
    m = re.search(r"(\d{1,2}):(\d{2})\s*(am|pm)", text, re.IGNORECASE)
    if not m:
        raise ValueError(f"Unparseable am/pm time: {text!r}")
    hour = int(m.group(1))
    minute = int(m.group(2))
    meridiem = m.group(3).lower()
    if not (1 <= hour <= 12 and 0 <= minute <= 59):
        raise ValueError(f"Out-of-range am/pm time: {text!r}")
    if meridiem == "am":
        hour = 0 if hour == 12 else hour
    else:
        hour = hour if hour == 12 else hour + 12
    return f"{hour:02d}:{minute:02d}"


def parse_datetime_field(rec_id: int, dt_raw: str, notes: str) -> dict[str, str]:
    """Parse NASA TR R-277 Date_and_Time string into strict ISO 8601 components."""
    dt = dt_raw.strip().rstrip(",").strip()
    date_iso = ""
    date_end_iso = ""
    time_start_iso = ""
    time_end_iso = ""
    date_precision = ""
    is_approx = 1 if "~" in dt else 0

    if rec_id in SPECIAL_DATES:
        date_iso, date_end_iso, date_precision, time_start_iso, time_end_iso = SPECIAL_DATES[rec_id]
    else:
        m_year = re.match(r"^(1[5-9]\d{2})(.*)$", dt)
        if not m_year:
            raise ValueError(f"ID {rec_id}: cannot parse year from {dt!r}")
        year = int(m_year.group(1))
        rest = m_year.group(2).strip()

        if not rest:
            date_iso = f"{year:04d}"
            date_precision = "year"
        else:
            m_month = re.match(
                r"^(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\b(.*)$",
                rest,
                re.IGNORECASE,
            )
            if not m_month:
                raise ValueError(f"ID {rec_id}: cannot parse month from {dt!r}")
            month = MONTHS[m_month.group(1).lower()]
            rest2 = m_month.group(2).strip()

            if not rest2:
                date_iso = f"{year:04d}-{month:02d}"
                date_precision = "month"
            else:
                m_range = re.match(r"^(\d{1,2})\s*[-–]\s*(\d{1,2})(.*)$", rest2)
                if m_range:
                    d1, d2 = int(m_range.group(1)), int(m_range.group(2))
                    date_iso = f"{year:04d}-{month:02d}-{d1:02d}"
                    date_end_iso = f"{year:04d}-{month:02d}-{d2:02d}"
                    date_precision = "date_range"
                    rest3 = m_range.group(3).lstrip(",").strip()
                else:
                    m_day = re.match(r"^(\d{1,2})(.*)$", rest2)
                    if not m_day:
                        raise ValueError(f"ID {rec_id}: cannot parse day from {dt!r}")
                    d1 = int(m_day.group(1))
                    date_iso = f"{year:04d}-{month:02d}-{d1:02d}"
                    date_precision = "exact_date"
                    rest3 = m_day.group(2).lstrip(",").strip()

                if rest3:
                    if re.search(r"\b(?:am|pm)\b", rest3, re.IGNORECASE):
                        time_start_iso = parse_ampm_time(rest3)
                        if date_precision == "exact_date":
                            date_precision = "exact_datetime"
                    else:
                        times = re.findall(r"(\d{1,2})h\s*(\d{2})m(?:\s*(\d{2})s)?", rest3)
                        if not times:
                            raise ValueError(f"ID {rec_id}: unparsed time portion {rest3!r}")
                        h1, m1, s1 = times[0]
                        if not (0 <= int(h1) <= 24 and 0 <= int(m1) <= 59):
                            raise ValueError(f"ID {rec_id}: out-of-range start time {times[0]}")
                        time_start_iso = f"{int(h1):02d}:{int(m1):02d}" + (f":{int(s1):02d}" if s1 else "")
                        if len(times) >= 2:
                            h2, m2, s2 = times[-1]
                            if not (0 <= int(h2) <= 24 and 0 <= int(m2) <= 59):
                                raise ValueError(f"ID {rec_id}: out-of-range end time {times[-1]}")
                            time_end_iso = f"{int(h2):02d}:{int(m2):02d}" + (f":{int(s2):02d}" if s2 else "")
                        if date_precision == "exact_date":
                            date_precision = "exact_datetime"

    validate_iso_date(date_iso)
    if date_end_iso:
        validate_iso_date(date_end_iso)

    has_time = bool(time_start_iso)
    time_scale = infer_time_scale(notes, has_time)
    z_suffix = "Z" if time_scale == "UT" else ""

    # Handle single-date time intervals crossing midnight (e.g., 23:00 - 01:00)
    if date_iso and not date_end_iso and time_start_iso and time_end_iso and time_end_iso < time_start_iso:
        next_day = datetime.date.fromisoformat(date_iso) + datetime.timedelta(days=1)
        date_end_iso = next_day.isoformat()

    datetime_start_iso = (
        f"{date_iso}T{time_start_iso}{z_suffix}"
        if (len(date_iso) == 10 and time_start_iso)
        else date_iso
    )

    if date_end_iso and time_end_iso:
        datetime_end_iso = f"{date_end_iso}T{time_end_iso}{z_suffix}"
    elif date_end_iso:
        datetime_end_iso = date_end_iso
    elif len(date_iso) == 10 and time_end_iso:
        datetime_end_iso = f"{date_iso}T{time_end_iso}{z_suffix}"
    else:
        datetime_end_iso = ""

    return {
        "datetime_start_iso": datetime_start_iso,
        "datetime_end_iso": datetime_end_iso,
        "date_iso": date_iso,
        "date_end_iso": date_end_iso,
        "time_start_iso": time_start_iso,
        "time_end_iso": time_end_iso,
        "time_scale": time_scale,
        "time_is_approx": str(is_approx) if has_time else "",
        "date_precision": date_precision,
    }


def split_location_duration(rec_id: int, raw_field: str) -> tuple[str, str]:
    """Separate lunar feature/location from embedded duration string."""
    s = raw_field.strip()
    if not s:
        return "", ""
    if rec_id == 450:
        return "Cobrahead, Aristarchus", "Cobrahead: 3 min; Aristarchus: 1 min"
    if rec_id == 437:
        return "Whole moon", ""
    if ";" in s:
        loc, dur = s.split(";", 1)
        return loc.strip(), dur.strip()
    if ":" in s:
        loc, dur = s.split(":", 1)
        return loc.strip(), dur.strip()
    # Pure duration with no feature name (e.g., '1½ min', '3 hr', '45 min')
    if re.match(
        r"^(?:~?\s*\d+(?:[.,/]\d+|½)?\s*(?:min|hr|hrs|sec|secs|hour|hours)\b.*)$",
        s,
        re.IGNORECASE,
    ):
        return "", s
    return s, ""


def process_catalog(input_path: Path, output_path: Path) -> None:
    if not input_path.is_file():
        sys.exit(f"ERROR: Input file not found: {input_path}")

    with input_path.open("r", encoding="utf-8-sig", newline="") as fin:
        reader = csv.reader(fin, delimiter=",", quotechar='"')
        try:
            header = next(reader)
        except StopIteration:
            sys.exit("ERROR: Input CSV is empty.")

        header = [h.strip() for h in header]
        if header != EXPECTED_HEADER:
            sys.exit(
                f"ERROR: Unexpected header.\n  Expected: {EXPECTED_HEADER}\n  Found:    {header}"
            )

        cleaned_rows = []
        seen_ids: set[int] = set()
        prev_exact_date: datetime.date | None = None
        prev_exact_id: int | None = None
        chron_inversions: list[tuple[int, str, int, str]] = []
        stats = {
            "total": 0,
            "with_time": 0,
            "ut_times": 0,
            "local_times": 0,
            "with_duration": 0,
            "with_qa_flag": 0,
            "precision_counts": {},
        }

        for line_num, row in enumerate(reader, start=2):
            if len(row) != 7:
                sys.exit(
                    f"ERROR: Malformed RFC 4180 CSV at line {line_num}: expected 7 fields, "
                    f"found {len(row)}."
                )

            rec_id_str, dt_raw, loc_dur_raw, desc_raw, obs_raw, ref_raw, notes_raw = [
                c.strip() for c in row
            ]
            rec_id = int(rec_id_str)
            if rec_id in seen_ids:
                sys.exit(f"ERROR: Duplicate ID {rec_id} at line {line_num}.")
            seen_ids.add(rec_id)

            qa_flags = []
            if not desc_raw:
                qa_flags.append("empty_description_in_source")
            if not obs_raw:
                qa_flags.append("empty_observer_in_source")

            dt_parsed = parse_datetime_field(rec_id, dt_raw, notes_raw)
            location, duration = split_location_duration(rec_id, loc_dur_raw)

            if len(dt_parsed["date_iso"]) == 10:
                cur_date = datetime.date.fromisoformat(dt_parsed["date_iso"])
                if prev_exact_date is not None and cur_date < prev_exact_date:
                    chron_inversions.append(
                        (prev_exact_id, prev_exact_date.isoformat(), rec_id, cur_date.isoformat())
                    )
                prev_exact_date = cur_date
                prev_exact_id = rec_id

            cleaned_rows.append(
                {
                    "id": rec_id,
                    **dt_parsed,
                    "datetime_raw": dt_raw,
                    "location": location,
                    "duration": duration,
                    "description": desc_raw,
                    "observer": obs_raw,
                    "reference": ref_raw,
                    "notes": notes_raw,
                    "qa_flag": ";".join(qa_flags),
                }
            )

            stats["total"] += 1
            if dt_parsed["time_start_iso"]:
                stats["with_time"] += 1
                if dt_parsed["time_scale"] == "UT":
                    stats["ut_times"] += 1
                else:
                    stats["local_times"] += 1
            if duration:
                stats["with_duration"] += 1
            if qa_flags:
                stats["with_qa_flag"] += 1
            p = dt_parsed["date_precision"]
            stats["precision_counts"][p] = stats["precision_counts"].get(p, 0) + 1

    expected_ids = set(range(1, stats["total"] + 1))
    if seen_ids != expected_ids:
        missing = sorted(expected_ids - seen_ids)
        extra = sorted(seen_ids - expected_ids)
        sys.exit(f"ERROR: Non-contiguous IDs. Missing={missing}, Extra={extra}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as fout:
        writer = csv.DictWriter(
            fout,
            fieldnames=OUTPUT_COLUMNS,
            delimiter=",",
            quotechar='"',
            quoting=csv.QUOTE_MINIMAL,
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(cleaned_rows)

    print(f"OK: Wrote {stats['total']} rows x {len(OUTPUT_COLUMNS)} columns -> {output_path}")
    print(f"  IDs contiguous: 1..{stats['total']}")
    print(f"  Chronological inversions (exact dates): {len(chron_inversions)}")
    for inv in chron_inversions:
        print(f"    WARNING inversion: ID {inv[0]} ({inv[1]}) -> ID {inv[2]} ({inv[3]})")
    print(
        f"  Records with ISO time: {stats['with_time']} "
        f"(UT: {stats['ut_times']}, Local/Berlin: {stats['local_times']})"
    )
    print(f"  Records with extracted duration: {stats['with_duration']}")
    print(f"  Records with source-completeness qa_flag: {stats['with_qa_flag']}")
    print("  Date precision breakdown:")
    for k, v in sorted(stats["precision_counts"].items(), key=lambda x: -x[1]):
        print(f"    {k:16s}: {v}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Normalize NASA TR R-277 raw CSV into ISO 8601 FAIR CSV (stdlib only)."
    )
    parser.add_argument("input_csv", type=Path, help="Path to 7-column RFC 4180 raw CSV.")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("NASA_TR_R-277_FAIR.csv"),
        help="Path to output normalized CSV (default: NASA_TR_R-277_FAIR.csv).",
    )
    args = parser.parse_args()
    process_catalog(args.input_csv, args.output)


if __name__ == "__main__":
    main()

# NASA TR R-277 — Machine-Readable Tabular Rescue (1540–1967)

Standardized, UTF-8 (RFC 4180) tabular digitization and ISO 8601 normalization of the **579 historical records** compiled in **NASA Technical Report R-277**: *Chronological Catalog of Reported Lunar Events* (Middlehurst, Burley, Moore, & Welther, 1968).

This repository is strictly a **Data Rescue** effort released openly to the scientific community. **It introduces zero theories, physical interpretations, filtering, or assumptions.**

---

## Credit & Licensing

**All intellectual and scientific credit belongs exclusively to NASA and the original authors** (Barbara M. Middlehurst, Jaylee M. Burley, Patrick Moore, and Barbara L. Welther, 1968). The original report is a U.S. Government work in the public domain. The curator (Aimar Rollán-González) waives all rights and requires **no attribution (no CC BY)** for the digitization work.

* **Data & Documentation (`data/`, `README.md`):** [CC0 1.0 Universal (Public Domain Dedication)](https://creativecommons.org/publicdomain/zero/1.0/)
* **ETL Code (`src/etl_tr277.py`):** [MIT License](https://opensource.org/licenses/MIT)

### Original Source
> Middlehurst, B. M., Burley, J. M., Moore, P., & Welther, B. L. (1968). *Chronological Catalog of Reported Lunar Events* (NASA Technical Report R-277). National Aeronautics and Space Administration, Washington, D.C.

---

## Repository Structure

```text
.
├── data/
│   ├── raw/
│   │   └── NASA_TR_R-277_RAW_RFC4180.csv   # Verified raw transcription (579 rows × 7 cols)
│   └── processed/
│       └── NASA_TR_R-277_FAIR.csv          # Normalized FAIR / ISO 8601 output (579 rows × 18 cols)
├── src/
│   └── etl_tr277.py                        # Zero-dependency Python 3 ETL & validation script
└── README.md
```

---

## Hybrid Data Rescue Workflow

Because the 1968 scanned PDF tables exhibit severe degradation for traditional OCR tools, a two-stage hybrid pipeline was used to separate extraction from reproducible transformation:

1. **Extraction & Manual Audit (`data/raw/`):**
   * Each table page of the original NASA TR R-277 PDF was split and converted into individual JPG images.
   * Images were transcribed into tabular CSV format using **Google Gemini**, followed by **manual line-by-line verification** against the original scanned PDF.
   * **Superscript footnotes preserved:** Original numeric superscript footnotes printed in the source tables were resolved into a dedicated `Notes` column rather than discarded or left merged into date strings.
   * The verified raw CSV (`NASA_TR_R-277_RAW_RFC4180.csv`) is preserved intact as an auditable baseline.
2. **Reproducible FAIR Transformation (`src/etl_tr277.py`):**
   * A zero-dependency Python 3 script (standard library only) ingests the raw CSV and produces `data/processed/NASA_TR_R-277_FAIR.csv` (UTF-8 without BOM, RFC 4180, LF).
   * The script parses dates and times into **ISO 8601** (distinguishing `UT` with `Z` suffix from local/Berlin times), splits embedded durations out of `location`, applies explicit and auditable errata fixes logged in `qa_flag`, and checks ID continuity (`1..579`) and chronological order.

### Reproduce Processed Dataset

```bash
python3 src/etl_tr277.py data/raw/NASA_TR_R-277_RAW_RFC4180.csv -o data/processed/NASA_TR_R-277_FAIR.csv
```

---

## Important Note on Bibliographic References

The `reference` column in both CSV files reproduces **only the abbreviated citations** exactly as printed inside the main chronological tables of NASA TR R-277 (e.g., *B.A.A. Lunar Sec. Circ.*, *Sirius*, *Azevado 1962*). **Complete bibliographic citations and full reference details must be consulted directly in the bibliography section of the original NASA TR R-277 PDF.**

---

## Output Schema (`NASA_TR_R-277_FAIR.csv`)

579 rows × 18 columns. Missing or inapplicable values are represented as empty strings (`""`).

| Column | Type | Description |
| :--- | :--- | :--- |
| `id` | `integer` | Original sequential catalog number (`1`–`579`). |
| `datetime_start_iso` | `string` | Start date/timestamp in ISO 8601 (`YYYY`, `YYYY-MM`, `YYYY-MM-DD`, or `YYYY-MM-DDTHH:MMZ`; `Z` omitted on local times). |
| `datetime_end_iso` | `string` | End date/timestamp in ISO 8601 for ranges or time intervals (`""` if single instant/date). |
| `date_iso` | `string` | Start date in ISO 8601 (`YYYY`, `YYYY-MM`, or `YYYY-MM-DD`). |
| `date_end_iso` | `string` | End date in ISO 8601 for multi-day or midnight-crossing entries. |
| `time_start_iso` | `string` | Start clock time (`HH:MM` or `HH:MM:SS`, 24-hour). |
| `time_end_iso` | `string` | End clock time (`HH:MM` or `HH:MM:SS`, 24-hour). |
| `time_scale` | `string` | Time scale inferred from source footnotes: `UT`, `local_berlin`, or `local_probable_berlin`. |
| `time_is_approx` | `integer` | `1` if raw time carries an approximation marker (`~`); `0` otherwise (`""` if no time). |
| `date_precision` | `string` | Temporal granularity: `exact_datetime`, `exact_date`, `date_range`, `multiple_dates`, `month`, `year`, or `ambiguous_or`. |
| `datetime_raw` | `string` | Literal date/time string preserved from the raw transcription (after auditable errata fixes). |
| `location` | `string` | Lunar feature or region name as listed in the original catalog. |
| `duration` | `string` | Event duration extracted from the original `Feature/Location` column. |
| `description` | `string` | Verbatim event description from NASA TR R-277. |
| `observer` | `string` | Observer name(s) as printed in the original table. |
| `reference` | `string` | Abbreviated citation as printed in the table (see original PDF for full references). |
| `notes` | `string` | Expanded text of the original superscript footnotes from NASA TR R-277. |
| `qa_flag` | `string` | Semicolon-delimited audit flags for script errata overrides or empty source fields. |
# Australian Fuel Market: Competitor Pricing & BI Pipeline

A modular Python ETL, competitor pricing analysis, live macro benchmark integration, and **Microsoft Power BI (PL-300) Kimball Star Schema** pipeline built on 5 years of daily station-level retail fuel data from FuelWatch Western Australia (December 2021 to December 2026, covering **1,827 active trading days** across **1,852 calendar days** and 9 retail brands), enriched with daily **Europe Brent Crude (FRED `DCOILBRENTEU`)** and **USD/AUD exchange rates (Frankfurter API)**.

The project quantifies 7-Eleven's competitive positioning, weekly price-cycle behaviour (Tuesday trough discounting vs Wednesday restoration hikes), crude-to-pump pass-through correlation, daily price spread relative to the cheapest major competitor, and discount timing across 195 de-clustered market drop episodes, with an automated daily **GitHub Actions** refresh feeding Power BI via web CSV endpoints.

---

## Key Commercial Findings

- **Brand Positioning (`183.5 cpl`, `-4.4 cpl` vs station-weighted market avg, Rank #3 of 9 overall, #2 among major networks)**: Across December 2021 to December 2026, 7-Eleven averaged `183.5 cpl` for regular Unleaded Petrol (`ULP`), sitting **`-4.4 cpl` below the station-weighted WA market average (`187.8 cpl`)**. Measured on same-day spread vs market average (so exited `Woolworths`, active in 2021 to 2022 only at `-1.0 cpl`, is compared apples-to-apples), brands range from value discounters `Metro` (`-7.6 cpl`) and `United` (`-6.3 cpl`) and `7-Eleven` (`-4.2 cpl`) up to `Puma` (`+2.6 cpl`) and `BP` (`+2.9 cpl`).
- **Brent Crude Pass-Through & Indicative Asymmetry Check (`r = +0.72` monthly levels, `r = +0.83` monthly changes, `79.7 AUD cpl` Brent avg)**: Converting global Europe Brent Crude from USD/bbl to AUD cents per litre (`brent_usd * usd_to_aud / 158.987 * 100`) lifts monthly level correlation across 60 complete months (`2021-12` to `2026-11`, excluding partial months with `< 15` days) to **`+0.73` market-wide** (`+0.72` for 7-Eleven, `+0.78` for independent `Metro`, vs `+0.66` on raw USD Brent). Crucially, correlating **month-on-month changes** ($\Delta\text{Brent}$ vs $\Delta\text{Retail}$, `n = 59`) strengthens correlation further to **`r = +0.83`** market-wide (**`+0.82`** for 7-Eleven), confirming the relationship is not spurious trend inflation. Testing for "rockets and feathers" asymmetry across months with $|\Delta\text{Brent}| \ge 2.0\text{ AUD cpl}$ shows higher point-estimate pass-through on crude rises (**`1.13x`**, `95% CI: 0.68x to 1.50x`, `n = 23`) than on crude falls (**`0.97x`**, `95% CI: 0.66x to 1.30x`, `n = 22`), but the `+0.16x` gap is **not statistically significant** (`95% CI: -0.39x to +0.64x`, permutation `p = 0.82`; `1.20x` vs `1.10x` for 7-Eleven, `p = 0.84`) and should be treated as indicative only. Across the 5-year window, 7-Eleven averaged a **`103.7 cpl` retail-to-Brent spread** (covering Australian fuel excise, GST, refining, distribution, and retail margin).
- **Daily Spread vs Cheapest Major Competitor (`+2.8 cpl` mean)**: Benchmarked against the 7 major multi-station networks (excluding micro-operator `Metro` and exited `Woolworths`), 7-Eleven priced **at or below the cheapest major rival on `46.7%` of all trading days (`853` of `1,827` days)**, and exceeded the `+5.0 cpl` pricing threshold on `27.0%` of days.
- **Weekly Price Cycle Dynamics (Tuesday Trough vs Wednesday Restoration Hike)**: The 5-year average masks a sharp weekly cycle where 7-Eleven averages **`172.1 cpl` on Tuesdays** before jumping to **`200.0 cpl` on Wednesdays** (a **`+27.9 cpl` weekly swing**).
- **Cycle Discount Timing (`195` Discrete Drop Episodes)**: Under Western Australia's FuelWatch 24-hour rule, retailers must lodge tomorrow's prices by 2:00 PM and hold them for 24 hours, so same-day price drops reflect shared weekly cycle timing rather than intraday competitive reaction (**118 of the 195 drop episodes fall on Thursdays**, the day after the Wednesday hike, plus 60 on Tuesdays). Across all 195 de-clustered episodes, `7-Eleven`, `Ampol`, `BP`, and `Coles Express` record **`0.0` day median discount timing (`100%` follow rate)**, whereas `Shell` (`1.0d` median, `2.3d` mean) and `Metro` (`4.0d` median, `4.7d` mean) discount later in the week.

---

## Methodological Definitions

1. **Exact Fuel Type Filter (`ULP` Only)**: Filters strictly to regular Unleaded Petrol (`PRODUCT_DESCRIPTION == "ULP"`), excluding Premium Unleaded (`PULP`, `95 RON`, `98 RON`), Diesel, and LPG so station-day observations are never distorted by higher-octane grades.
2. **Station-Weighted Market Average**: Daily market averages weight each brand's daily mean price by its active reporting station count on that day (`SUM(avg_price * station_count) / SUM(station_count)`).
3. **Major Network Benchmark vs All-Brand Panel**: Because station counts vary across brands (`Ampol` expands from ~83 to ~150 stations as `Coles Express` transitions; `Woolworths` exits after December 2022; `Metro` operates 2 to 7 sites), `dim_brand` includes an `is_major_network` flag separating the 7 major networks from `Metro` and `Woolworths`.
4. **Discrete Episode De-Clustering**: Consecutive days of cycle drops or restoration hikes are grouped into discrete episodes using a 5-day minimum separation window (`min_episode_gap_days = 5`), anchored on peer-brand movement excluding 7-Eleven.
5. **Market-Adjusted Weekly Anomaly Baseline**: The weekly report compares the current 7-day window against the strictly prior 56-day baseline (`[t-62, t-7]`) and subtracts the market-wide shift over the same window so macro fuel movements do not trigger false brand-level anomaly flags.

---

## Power BI Executive Dashboard (PL-300 Kimball Star Schema, 7-Eleven Theme)

Interactive workbook: [`powerbi/Fuel_pricing_analysis.pbix`](powerbi/Fuel_pricing_analysis.pbix) | Custom Theme: [`powerbi/7eleven_theme.json`](powerbi/7eleven_theme.json) | Data Model & DAX Reference: [`powerbi/POWER_BI_STAR_SCHEMA_GUIDE.md`](powerbi/POWER_BI_STAR_SCHEMA_GUIDE.md)

The 4-page branded Power BI report connects directly to this repository's `data/star_schema/*.csv` endpoints via `Web.Contents` and is kept current by the daily GitHub Actions workflow ([`.github/workflows/daily_refresh.yml`](.github/workflows/daily_refresh.yml)):
- **Page 0 (`Executive Landing Page`)**: 7-Eleven branded header with embedded date picker, 5 headline KPIs (7-Eleven avg, vs market, Brent Crude AUD cpl, retail-to-Brent spread, 14d pass-through correlation), Macro Driver Correlation Heatmap, Monthly Brent vs 7-Eleven Scatterplot with trend line, and Page Navigator.
- **Page 1 (`Executive Overview`)**: Brand Gap vs Same-Day Market Average (zero-centred), Weekly Price Cycle by Day of Week, and Monthly Price Gap Trend (`+5.0 cpl` pricing threshold).
- **Page 2 (`Cycle Discount Timing`)**: 195 de-clustered drop episodes (`118` on Thursdays), Median vs Mean Discount Timing by brand, and Day 0 to Day +7 post-drop trajectory matrix.
- **Page 3 (`Weekly Anomaly Watchlist`)**: Anchored 7-day pricing scorecard (`This Week Price`, `WoW Change`, `This Week vs Market`, `8-Week Baseline`, `Deviation`) and market-adjusted baseline deviation watchlist (`+/- 2.0 cpl`).

### Page 0: Executive Landing Page (7-Eleven Branded Overview & Brent Crude Pass-Through)
![Page 0: Executive Landing Page](outputs/powerbi_00_executive_landing.jpg)

### Page 1: Executive Market Positioning & Spread Overview
![Page 1: Executive Market Positioning & Spread Overview](outputs/powerbi_01_executive_overview.jpg)

### Page 2: Cycle Discount Timing Analysis
![Page 2: Cycle Drop Response & Competitor Lag Analysis](outputs/powerbi_02_competitor_response_lag.jpg)

### Page 3: Weekly Commercial Watchlist & Baseline Anomaly Monitor
![Page 3: Weekly Commercial Watchlist & Baseline Anomaly Monitor](outputs/powerbi_03_weekly_anomaly_watchlist.jpg)

### Kimball Dimensional Model View (`1:*` Star Schema)
![Kimball Dimensional Model View](outputs/powerbi_04_star_schema_model_view.png)

---

## Repository Structure

```text
fuel-market-competitor-pricing-australia/
├── run_pipeline.py                      # Unified CLI entrypoint (all, ingest, analyse, report, export-star-schema)
├── pyproject.toml                       # Python package metadata and test configuration
├── requirements.txt                     # Pinned runtime dependencies
├── src/
│   ├── __init__.py                      # Public package exports
│   ├── config.py                        # Typed PipelineConfig dataclass, brand tiers, and chart theme
│   ├── ingestion.py                     # Raw CSV ingestion, exact ULP filter, outlier checks, Parquet ETL
│   ├── analysis.py                      # Positioning, weekly cycle profile, spread, and episode discount timing
│   ├── reporting.py                     # Repeatable weekly briefing generator and market-adjusted anomaly detector
│   └── star_schema.py                   # Kimball Star Schema builder & Parquet/CSV exporter for Power BI
├── powerbi/
│   ├── Fuel_pricing_analysis.pbix       # Interactive Power BI executive dashboard workbook
│   └── POWER_BI_STAR_SCHEMA_GUIDE.md    # Kimball ER diagram, DAX measure library, and PL-300 report layout
├── tests/
│   └── test_pipeline.py                 # Automated unit & integration test suite (9 test cases)
├── notebooks/                           # Archived initial exploratory notebooks (superseded by src/)
├── outputs/                             # Generated visualisations, briefings, and Power BI dashboard views
│   ├── powerbi_00_executive_landing.jpg
│   ├── powerbi_01_executive_overview.jpg
│   ├── powerbi_02_competitor_response_lag.jpg
│   ├── powerbi_03_weekly_anomaly_watchlist.jpg
│   ├── powerbi_04_star_schema_model_view.png
│   ├── 01_market_positioning.png
│   ├── 02_price_spread.png
│   ├── 03_spread_distribution.png
│   ├── 04_response_lag.png
│   ├── 05_response_curves.png
│   ├── 06_7eleven_weekly_trend.png
│   ├── 07_weekly_price_cycle.png
│   └── weekly_report_2025_05_31.png
└── data/
    ├── raw/                             # 42 monthly FuelWatch CSV files (Dec 2021 to May 2025, local)
    ├── processed/                       # Cleaned station-level and daily brand Parquet/CSV files
    └── star_schema/                     # 6 Kimball Dimension & Fact tables (Parquet & CSV) for Power BI
```

---

## Quick Start & CLI Usage

### 1. Install Dependencies
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

### 2. Run the Full Pipeline
With the 42 monthly FuelWatch CSV files in `data/raw/`, execute the complete end-to-end workflow (ingestion, competitor & weekly cycle analysis, weekly report generation, and Power BI Star Schema export):

```bash
python3 run_pipeline.py all
```

Or run individual pipeline stages:

```bash
python3 run_pipeline.py ingest
python3 run_pipeline.py analyse
python3 run_pipeline.py report --report-date 2025-05-31 --historical-date 2023-06-30
python3 run_pipeline.py export-star-schema
```

### 3. Run Unit & Integration Tests (9 Tests)
```bash
python3 -m unittest discover -s tests -p "test_*.py" -v
```

---

## Data Source & Notes

**Disclaimer**: This is an independent project built using publicly available data and is not affiliated with, endorsed by, or prepared on behalf of 7-Eleven.

**FuelWatch Western Australia**  
Department of Energy, Mines, Industry Regulation and Safety  
https://www.fuelwatch.wa.gov.au/retail/historic  
Licence: Creative Commons Attribution 4.0 (CC BY 4.0)

**Note on Brand Network Transitions (`Coles Express` & `Woolworths`)**:
- `Woolworths` (`Caltex Woolworths`) is present through December 2022 (`366` days) before rebranding to `EG Ampol` / `Ampol`.
- `Coles Express` maintained ~80 reporting stations across WA through early 2024 before rapidly transitioning sites to `Ampol` following Ampol's acquisition, with its last WA FuelWatch station observation occurring on 13 May 2025.
- The exploratory notebooks in `notebooks/` are preserved as an archive of initial prototyping and are superseded by the modular `src/` package.

---

## Stack

Python 3 · pandas · NumPy · Matplotlib · Polars / PyArrow · Power BI (Kimball Star Schema & DAX) · unittest

---

## Author

**Shreya Nagaraju**  
Master of Data Science, Monash University  
Microsoft Certified: Power BI Data Analyst Associate (PL-300)  
[LinkedIn](https://www.linkedin.com/in/shreya-nagaraju) · [GitHub](https://github.com/ShreyaNagaraju)

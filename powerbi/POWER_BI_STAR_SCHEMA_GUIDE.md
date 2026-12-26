# Power BI (PL-300) Kimball Star Schema & DAX Specification

This guide documents the **Kimball Dimensional Model (Star Schema)**, **Power Query parameterised ingestion**, **DAX measure library**, and **3-page executive report layout** exported by [`src/star_schema.py`](../src/star_schema.py) for Microsoft Power BI Desktop.

---

## 1. Star Schema Architecture (6 Tables, Zero Orphan Tables, Zero Duplicate Fact Columns)

Running `python3 run_pipeline.py export-star-schema` (or `python3 run_pipeline.py all`) generates three Dimension tables and three Fact tables in `data/star_schema/`:

```mermaid
erDiagram
    DIM_DATE ||--o{ FACT_DAILY_BRAND_PRICING : "date_key"
    DIM_BRAND ||--o{ FACT_DAILY_BRAND_PRICING : "brand_key"
    DIM_DATE ||--o{ FACT_MARKET_DROP_RESPONSE : "date_key = event_date_key"
    DIM_BRAND ||--o{ FACT_MARKET_DROP_RESPONSE : "brand_key"
    DIM_DATE ||--o{ FACT_STATION_MONTHLY_PRICING : "date_key"
    DIM_BRAND ||--o{ FACT_STATION_MONTHLY_PRICING : "brand_key"
    DIM_LOCATION ||--o{ FACT_STATION_MONTHLY_PRICING : "location_key"
    DIM_DATE ||--o{ FACT_DAILY_MACRO_BENCHMARK : "date_key"

    DIM_DATE {
        int date_key PK "YYYYMMDD surrogate key"
        date date "Calendar date (2021-12-01..2025-05-31)"
        int year "Calendar year"
        int quarter "Quarter (1..4)"
        string year_quarter "e.g. 2024-Q2"
        int month "Month number (1..12)"
        string month_name "Full month name"
        string month_short "3-letter month name"
        string year_month "YYYY-MM"
        int week_of_year "ISO week number"
        int day_of_week "ISO day (1=Mon..7=Sun)"
        string day_name "Day name"
        boolean is_weekend "True for Sat/Sun"
        boolean is_monday "True for Mondays"
    }

    DIM_BRAND {
        int brand_key PK "Surrogate key (1..9)"
        string brand_name "Canonical retail brand"
        string brand_tier "Value / Mid-Market / Major"
        string brand_hex_colour "Brand colour hex code"
        boolean is_focus_brand "True for 7-Eleven"
        boolean is_major_network "True for 7 major networks (excludes Metro & Woolworths)"
    }

    DIM_LOCATION {
        int location_key PK "Station surrogate key (1..659)"
        string station_name "Trading name"
        string address "Street address"
        string suburb "Suburb / Locality"
        string region "WA FuelWatch region"
    }

    FACT_DAILY_BRAND_PRICING {
        int date_key FK "Links to dim_date.date_key"
        int brand_key FK "Links to dim_brand.brand_key"
        float avg_price_cpl "Daily mean exact ULP price (cpl)"
        float median_price_cpl "Daily median ULP price (cpl)"
        float min_price_cpl "Daily min station price (cpl)"
        float max_price_cpl "Daily max station price (cpl)"
        int station_count "Active reporting stations"
        float weighted_price_sum_cpl "avg_price_cpl * station_count for weighted market avg"
        float daily_price_change_cpl "Day-on-day brand price change (cpl)"
        float rolling_7d_price_cpl "7-day rolling mean (cpl)"
        float rolling_56d_baseline_cpl "Prior 8-week rolling baseline excluding current week (cpl)"
        float daily_market_avg_cpl "Station-weighted daily market average (cpl)"
        float daily_cheapest_competitor_cpl "Cheapest major competitor brand (cpl)"
        float spread_vs_market_cpl "Brand price minus station-weighted market avg (cpl)"
        float spread_vs_cheapest_competitor_cpl "Brand price minus cheapest major rival (cpl)"
        int daily_price_rank "Daily rank (1 = cheapest)"
        float deviation_from_8wk_baseline_cpl "Market-adjusted deviation vs prior 8-wk baseline (cpl)"
        boolean is_anomaly_2cpl "True when |market-adjusted deviation| > 2.0 cpl"
        boolean is_spread_over_5cpl "True when spread vs cheapest major > 5.0 cpl"
        boolean is_at_or_below_cheapest_competitor "True when spread <= 0.0 cpl"
        boolean is_market_drop_event_day "True on discrete drop episode start dates"
    }

    FACT_MARKET_DROP_RESPONSE {
        int event_id "Discrete drop episode ID (1..146)"
        int event_date_key FK "Links to dim_date.date_key"
        int brand_key FK "Links to dim_brand.brand_key"
        float market_drop_cpl "Peer market avg drop on episode start (cpl)"
        float pre_event_price_cpl "Brand price 1 day before episode"
        int lag_days "Days until brand drops >= 2.0 cpl"
        boolean followed_within_14d "True if followed within 14 days"
        float day_0_change_cpl "Price change on episode day (cpl)"
        float day_1_change_cpl "Price change +1 day (cpl)"
        float day_2_change_cpl "Price change +2 days (cpl)"
        float day_3_change_cpl "Price change +3 days (cpl)"
        float day_4_change_cpl "Price change +4 days (cpl)"
        float day_5_change_cpl "Price change +5 days (cpl)"
        float day_6_change_cpl "Price change +6 days (cpl)"
        float day_7_change_cpl "Price change +7 days (cpl)"
    }

    FACT_STATION_MONTHLY_PRICING {
        int date_key FK "Month-start YYYYMM01 linking to dim_date.date_key"
        int brand_key FK "Links to dim_brand.brand_key"
        int location_key FK "Links to dim_location.location_key"
        float avg_price_cpl "Monthly station mean ULP price (cpl)"
        float min_price_cpl "Monthly station min ULP price (cpl)"
        float max_price_cpl "Monthly station max ULP price (cpl)"
        int observation_days "Active reporting days in month"
    }

    FACT_DAILY_MACRO_BENCHMARK {
        int date_key FK "Links to dim_date.date_key"
        float brent_usd_per_bbl "Daily Europe Brent spot price (USD/bbl, FRED DCOILBRENTEU)"
        float usd_to_aud "Daily USD to AUD exchange rate (Frankfurter API)"
        float brent_aud_per_bbl "Daily Brent spot price in AUD/bbl"
        float brent_aud_cpl "Daily Brent spot price in AUD cents/litre"
        float brent_7d_avg_aud_cpl "7-day rolling mean Brent (AUD cpl)"
        float brent_lag_7d_aud_cpl "7-day lagged Brent (AUD cpl) for pass-through"
        float brent_lag_14d_aud_cpl "14-day lagged Brent (AUD cpl) for pass-through"
        float wa_market_avg_cpl "Station-weighted WA daily market avg (cpl)"
        float focus_brand_avg_cpl "7-Eleven daily avg ULP price (cpl)"
        float retail_minus_brent_cpl "WA market avg minus Brent crude (AUD cpl)"
        float focus_minus_brent_cpl "7-Eleven avg minus Brent crude (AUD cpl)"
    }
```

---

## 2. Power BI Model Hygiene & Relationships

1. **Disable Auto Date/Time**:
   - In Power BI Desktop, go to **File -> Options and settings -> Options -> Current File -> Data Load** and **uncheck `Auto date/time`**.
   - Fact tables (`fact_daily_brand_pricing`, `fact_market_drop_response`, `fact_station_monthly_pricing`) carry only integer surrogate keys (`date_key`, `event_date_key`, `brand_key`, `location_key`) and zero duplicate date/text columns.
2. **Delete Stray Tables & Rename `_Measures`**:
   - Delete any duplicate/stray table (`fuel-market-competitor-pricing-`) and ensure the measures table is named `_Measures` (not `_Measures (2)`).
3. **Configure Active `1:*` Single-Direction Relationships**:
   - `dim_date[date_key]` (`1`) -> `fact_daily_brand_pricing[date_key]` (`*`)
   - `dim_brand[brand_key]` (`1`) -> `fact_daily_brand_pricing[brand_key]` (`*`)
   - `dim_date[date_key]` (`1`) -> `fact_market_drop_response[event_date_key]` (`*`)
   - `dim_brand[brand_key]` (`1`) -> `fact_market_drop_response[brand_key]` (`*`)
   - `dim_date[date_key]` (`1`) -> `fact_station_monthly_pricing[date_key]` (`*`)
   - `dim_brand[brand_key]` (`1`) -> `fact_station_monthly_pricing[brand_key]` (`*`)
   - `dim_location[location_key]` (`1`) -> `fact_station_monthly_pricing[location_key]` (`*`)
   - `dim_date[date_key]` (`1`) -> `fact_daily_macro_benchmark[date_key]` (`*`)
4. **Mark `dim_date` as Date Table** using `dim_date[date]`, and sort `month_name`/`month_short` by `month` and `day_name` by `day_of_week`.

---

## 3. Core DAX Measures Library (Bug-Free, Blank-Guarded, Anchored Windows)

### A. Core Pricing, Station-Weighted Market Average & Benchmarks
```dax
Avg Retail Price (cpl) = 
AVERAGE(fact_daily_brand_pricing[avg_price_cpl])

Avg Spread vs Same-Day Market (cpl) = 
AVERAGE(fact_daily_brand_pricing[spread_vs_market_cpl])

Market Avg Price (cpl) = 
CALCULATE(
    DIVIDE(
        SUM(fact_daily_brand_pricing[weighted_price_sum_cpl]),
        SUM(fact_daily_brand_pricing[station_count])
    ),
    ALL(dim_brand)
)

7-Eleven Avg Price (cpl) = 
CALCULATE(
    [Avg Retail Price (cpl)],
    KEEPFILTERS(dim_brand[is_focus_brand] = TRUE())
)

7-Eleven vs Market Avg (cpl) = 
VAR FocusPx = [7-Eleven Avg Price (cpl)]
VAR MktPx = [Market Avg Price (cpl)]
RETURN
    IF(ISBLANK(FocusPx) || ISBLANK(MktPx), BLANK(), FocusPx - MktPx)

Price Spread vs Market Avg (cpl) = 
VAR BrandPx = [Avg Retail Price (cpl)]
VAR MktPx = [Market Avg Price (cpl)]
RETURN
    IF(ISBLANK(BrandPx) || ISBLANK(MktPx), BLANK(), BrandPx - MktPx)

Price Spread vs Cheapest Competitor (cpl) = 
CALCULATE(
    AVERAGE(fact_daily_brand_pricing[spread_vs_cheapest_competitor_cpl]),
    dim_brand[is_focus_brand] = TRUE()
)

% Days Spread > 5 cpl = 
VAR TotalDays = CALCULATE(
    COUNTROWS(fact_daily_brand_pricing),
    dim_brand[is_focus_brand] = TRUE()
)
VAR HighSpreadDays = CALCULATE(
    COUNTROWS(fact_daily_brand_pricing),
    dim_brand[is_focus_brand] = TRUE(),
    fact_daily_brand_pricing[is_spread_over_5cpl] = TRUE()
)
RETURN
    DIVIDE(HighSpreadDays, TotalDays, 0)

% Days At or Below Cheapest Rival = 
VAR TotalDays = CALCULATE(
    COUNTROWS(fact_daily_brand_pricing),
    dim_brand[is_focus_brand] = TRUE()
)
VAR ParityDays = CALCULATE(
    COUNTROWS(fact_daily_brand_pricing),
    dim_brand[is_focus_brand] = TRUE(),
    fact_daily_brand_pricing[is_at_or_below_cheapest_competitor] = TRUE()
)
RETURN
    DIVIDE(ParityDays, TotalDays, 0)
```

### B. Anchored 7-Day Windows & Market-Adjusted Anomaly Detection
*(Anchors "This Week" to the final 7 days of the selected date context and excludes the current week from the 8-week baseline, adjusting for market-wide shifts)*
```dax
This Week Price (cpl) = 
VAR MaxDate = MAX(dim_date[date])
RETURN
    CALCULATE(
        [Avg Retail Price (cpl)],
        DATESINPERIOD(dim_date[date], MaxDate, -7, DAY)
    )

This Week Market Avg (cpl) = 
VAR MaxDate = MAX(dim_date[date])
RETURN
    CALCULATE(
        [Market Avg Price (cpl)],
        DATESINPERIOD(dim_date[date], MaxDate, -7, DAY)
    )

This Week vs Market (cpl) = 
VAR BrandWk = [This Week Price (cpl)]
VAR MktWk = [This Week Market Avg (cpl)]
RETURN
    IF(ISBLANK(BrandWk) || ISBLANK(MktWk), BLANK(), BrandWk - MktWk)

Prior Week Price (cpl) = 
VAR MaxDate = MAX(dim_date[date])
RETURN
    CALCULATE(
        [Avg Retail Price (cpl)],
        DATESINPERIOD(dim_date[date], MaxDate - 7, -7, DAY)
    )

WoW Price Change (cpl) = 
VAR CurrWk = [This Week Price (cpl)]
VAR PrevWk = [Prior Week Price (cpl)]
RETURN
    IF(ISBLANK(CurrWk) || ISBLANK(PrevWk), BLANK(), CurrWk - PrevWk)

Rolling 8-Week Baseline (cpl) = 
VAR MaxDate = MAX(dim_date[date])
RETURN
    IF(
        ISBLANK([This Week Price (cpl)]),
        BLANK(),
        CALCULATE(
            [Avg Retail Price (cpl)],
            DATESINPERIOD(dim_date[date], MaxDate - 7, -56, DAY)
        )
    )

Deviation from 8-Week Baseline (cpl) = 
VAR MaxDate = MAX(dim_date[date])
VAR BrandCurr = [This Week Price (cpl)]
VAR BrandBase = [Rolling 8-Week Baseline (cpl)]
VAR MktCurr = CALCULATE([Market Avg Price (cpl)], DATESINPERIOD(dim_date[date], MaxDate, -7, DAY))
VAR MktBase = CALCULATE([Market Avg Price (cpl)], DATESINPERIOD(dim_date[date], MaxDate - 7, -56, DAY))
VAR MarketShift = MktCurr - MktBase
RETURN
    IF(
        ISBLANK(BrandCurr) || ISBLANK(BrandBase),
        BLANK(),
        (BrandCurr - BrandBase) - MarketShift
    )

Anomaly Status Flag = 
VAR Dev = [Deviation from 8-Week Baseline (cpl)]
RETURN
    SWITCH(
        TRUE(),
        ISBLANK(Dev), "Inactive in Period",
        Dev > 2.0, "Above Baseline (> +2 cpl)",
        Dev < -2.0, "Below Baseline (< -2 cpl)",
        "Normal Range"
    )
```

### C. Discrete Drop Episode, Discount Timing & Weekly Cycle Measures
```dax
Total Drop Episodes = 
DISTINCTCOUNT(fact_market_drop_response[event_id])

Median Discount Timing (Days) = 
MEDIAN(fact_market_drop_response[lag_days])

Mean Discount Timing (Days) = 
AVERAGE(fact_market_drop_response[lag_days])

Drop Event Follow Rate % = 
VAR TotalEvents = COUNTROWS(fact_market_drop_response)
VAR FollowedEvents = CALCULATE(
    COUNTROWS(fact_market_drop_response),
    fact_market_drop_response[followed_within_14d] = TRUE()
)
RETURN
    DIVIDE(FollowedEvents, TotalEvents, 0)

7-Eleven Median Discount Timing (Days) = 
CALCULATE(
    [Median Discount Timing (Days)],
    dim_brand[is_focus_brand] = TRUE()
)

7-Eleven Drop Follow Rate % = 
CALCULATE(
    [Drop Event Follow Rate %],
    dim_brand[is_focus_brand] = TRUE()
)

7-Eleven Avg Day 3 Post-Drop Change (cpl) = 
CALCULATE(
    AVERAGE(fact_market_drop_response[day_3_change_cpl]),
    dim_brand[is_focus_brand] = TRUE()
)

Day 0 Change (cpl) = 
AVERAGE(fact_market_drop_response[day_0_change_cpl])

Day +1 Change (cpl) = 
AVERAGE(fact_market_drop_response[day_1_change_cpl])

Day +3 Change (cpl) = 
AVERAGE(fact_market_drop_response[day_3_change_cpl])

Day +5 Change (cpl) = 
AVERAGE(fact_market_drop_response[day_5_change_cpl])

Day +7 Change (cpl) = 
AVERAGE(fact_market_drop_response[day_7_change_cpl])

Avg Daily Price Change (cpl) = 
AVERAGE(fact_daily_brand_pricing[daily_price_change_cpl])
```

### D. Dynamic Executive Takeaway Banners (Zero Hardcoded Numbers, No `+-` Sign Bug)
```dax
Executive Takeaway = 
"Key Insight: In the selected period, 7-Eleven averaged "
    & FORMAT([7-Eleven Avg Price (cpl)], "0.0") & " cpl ("
    & FORMAT([7-Eleven vs Market Avg (cpl)], "+0.0;-0.0;0.0")
    & " cpl vs the station-weighted market average of "
    & FORMAT([Market Avg Price (cpl)], "0.0") & " cpl), and priced at or below the cheapest major rival on "
    & FORMAT([% Days At or Below Cheapest Rival], "0.0%")
    & " of days (mean spread "
    & FORMAT([Price Spread vs Cheapest Competitor (cpl)], "+0.0;-0.0;0.0") & " cpl)."

Discount Timing Takeaway = 
VAR EpCount = [Total Drop Episodes]
VAR ThuCount = CALCULATE([Total Drop Episodes], dim_date[day_of_week] = 4)
VAR SeTiming = [7-Eleven Median Discount Timing (Days)]
VAR SeFollow = [7-Eleven Drop Follow Rate %]
VAR ShellTiming = CALCULATE([Median Discount Timing (Days)], dim_brand[brand_name] = "Shell")
VAR MetroFollow = CALCULATE([Drop Event Follow Rate %], dim_brand[brand_name] = "Metro")
RETURN
    "Key Insight: Across " & FORMAT(EpCount, "#,##0")
    & " de-clustered price-drop episodes (" & FORMAT(ThuCount, "#,##0")
    & " on Thursdays under WA's 2pm FuelWatch lodgement cycle), 7-Eleven discounts on the same cycle day as Ampol, BP, and Coles Express ("
    & FORMAT(SeTiming, "0.0") & "d median timing, " & FORMAT(SeFollow, "0%")
    & " follow rate), whereas Shell discounts " & FORMAT(ShellTiming, "0.0")
    & "d later and independent Metro follows only " & FORMAT(MetroFollow, "0%") & " of episodes."

Brand Positioning Chart Title = 
VAR FocusSpread = CALCULATE([Avg Spread vs Same-Day Market (cpl)], dim_brand[is_focus_brand] = TRUE())
VAR VisibleBrands =
    FILTER(
        ALLSELECTED(dim_brand[brand_name]),
        NOT(ISBLANK([Avg Spread vs Same-Day Market (cpl)]))
    )
VAR TotalBrands = COUNTROWS(VisibleBrands)
VAR FocusRank =
    COUNTROWS(
        FILTER(VisibleBrands, [Avg Spread vs Same-Day Market (cpl)] < FocusSpread)
    ) + 1
RETURN
    IF(
        ISBLANK(FocusSpread),
        "Brand Price Gap vs Same-Day Market Average (cpl)",
        "Brand Gap vs Same-Day Market Avg (7-Eleven Rank #" & FocusRank & " Cheapest of " & TotalBrands & ")"
    )

Deviation Bar Colour = 
VAR Dev = [Deviation from 8-Week Baseline (cpl)]
RETURN
    SWITCH(
        TRUE(),
        ISBLANK(Dev), "#CBD5E1",
        Dev < -2.0, "#007041",
        Dev > 2.0, "#DC2626",
        "#84B59F"
    )

### E. Crude Oil Macro Benchmark & Contextual Period Averages
```dax
Brent Crude Avg (AUD cpl) =
AVERAGE(fact_daily_macro_benchmark[brent_aud_cpl])

Brent Crude 14d Lagged (AUD cpl) =
AVERAGE(fact_daily_macro_benchmark[brent_lag_14d_aud_cpl])

7-Eleven Retail-to-Brent Spread (cpl) =
AVERAGE(fact_daily_macro_benchmark[focus_minus_brent_cpl])

WA Market Retail-to-Brent Spread (cpl) =
AVERAGE(fact_daily_macro_benchmark[retail_minus_brent_cpl])

Brent 14d Pass-Through Correlation (r) =
VAR ValidRows =
    FILTER(
        fact_daily_macro_benchmark,
        NOT(ISBLANK(fact_daily_macro_benchmark[brent_lag_14d_aud_cpl]))
            && NOT(ISBLANK(fact_daily_macro_benchmark[wa_market_avg_cpl]))
    )
VAR MeanX = AVERAGEX(ValidRows, fact_daily_macro_benchmark[brent_lag_14d_aud_cpl])
VAR MeanY = AVERAGEX(ValidRows, fact_daily_macro_benchmark[wa_market_avg_cpl])
VAR CovXY =
    SUMX(
        ValidRows,
        (fact_daily_macro_benchmark[brent_lag_14d_aud_cpl] - MeanX)
            * (fact_daily_macro_benchmark[wa_market_avg_cpl] - MeanY)
    )
VAR StdX =
    SQRT(SUMX(ValidRows, (fact_daily_macro_benchmark[brent_lag_14d_aud_cpl] - MeanX) ^ 2))
VAR StdY =
    SQRT(SUMX(ValidRows, (fact_daily_macro_benchmark[wa_market_avg_cpl] - MeanY) ^ 2))
RETURN
    DIVIDE(CovXY, StdX * StdY)

7-Eleven All-Period Avg Price (cpl) =
CALCULATE([7-Eleven Avg Price (cpl)], ALL(dim_date))

7-Eleven Price vs All-Period Avg Label =
VAR Curr = [7-Eleven Avg Price (cpl)]
VAR Hist = [7-Eleven All-Period Avg Price (cpl)]
RETURN
    "All-Period Avg: " & FORMAT(Hist, "0.0") & " cpl (" & FORMAT(Curr - Hist, "+0.0;-0.0;0.0") & ")"
```

Watchlist Takeaway = 
VAR EndDateStr = FORMAT(MAX(dim_date[date]), "dd MMM yyyy")
VAR FlaggedBrands = COUNTROWS(
    FILTER(
        VALUES(dim_brand[brand_name]),
        ABS([Deviation from 8-Week Baseline (cpl)]) > 2.0
    )
)
RETURN
    "Key Insight: For the 7-day window ending " & EndDateStr & ", "
    & FORMAT(FlaggedBrands, "0")
    & " brand(s) deviated by more than +/- 2.0 cpl from their prior 8-week baseline after adjusting for market-wide movement."
```

---

## 4. Recommended 4-Page Branded Executive Dashboard Layout (7-Eleven Theme)

Apply [`powerbi/7eleven_theme.json`](7eleven_theme.json) via **View -> Themes -> Browse for themes** to set the 7-Eleven palette (`#007041` primary green, `#E2001A` red accent, `#F58220` orange accent, `#F8FAFC` light canvas) and clean card/table defaults across all pages.

0. **Page 0 (`Executive Landing Page`)**:
   - Branded 7-Eleven Top Header Bar (`#007041` background, white title `7-Eleven WA Commercial Fuel Pricing Intelligence`, subtle red `#E2001A` and orange `#F58220` accent bar).
   - 5 Headline KPI Cards (with contextual all-period benchmark sub-labels via `7-Eleven Price vs All-Period Avg Label`): `7-Eleven Avg Price (cpl)`, `7-Eleven vs Market Avg (cpl)`, `Brent Crude Avg (AUD cpl)`, `7-Eleven Retail-to-Brent Spread (cpl)`, and `Brent 14d Pass-Through Correlation (r)`.
   - Hero Visual: **WA Retail ULP vs Brent Crude (AUD cpl)** dual-series line chart showing how global crude volatility transmits to Perth pump prices (with a 14-day lagged Brent comparison).
   - 3 Page Navigation Buttons (**Market Positioning & Cycle**, **Cycle Discount Timing**, **Weekly Anomaly Watchlist**) jumping directly to Pages 1 to 3.
1. **Page 1 (`Executive Overview`)**:
   - Top Banner: `Executive Takeaway`
   - Slicers (clean titles): `Date Range` (`dim_date[date]`), `Brand Tier` (`dim_brand[brand_tier]`).
   - 4 KPI Cards (full, non-truncated labels): `7-Eleven Avg Price (cpl)` (`181.6 cpl`), `7-Eleven vs Market Avg (cpl)` (`-3.4 cpl`), `7-Eleven Spread vs Cheapest Rival (cpl)` (`+3.1 cpl`), `% Days At or Below Cheapest Rival` (`46.2%`).
   - Top-Left Visual: **Brand Gap vs Same-Day Market Average** horizontal bar chart plotting `Avg Spread vs Same-Day Market (cpl)` (zero-centred axis from Metro `-5.8` and United `-5.7` to 7-Eleven `-3.3`, Woolworths `-1.0`, and Shell `+2.5`). Using same-day market spread removes truncated-axis exaggeration and ensures Woolworths (2021-2022 only) is compared apples-to-apples against the market on the days it actually operated.
   - Top-Right Visual: **Weekly Price Cycle by Day of Week** line/column chart (`dim_date[day_name]` sorted by `dim_date[day_of_week]`) showing average daily ULP price by day of week (highlighting 7-Eleven's Tuesday trough at `169.5 cpl` and Wednesday restoration peak at `199.3 cpl`, rather than a 7-day rolling line that smooths out the weekly cycle).
   - Bottom Visual: Monthly `Price Gap Trend: 7-Eleven vs Cheapest Major Competitor` Area Chart with `year_month` -> `date` drill-down across `1,278` contiguous days. Dashed reference line marks the `+5.0 cpl` pricing threshold (no unsubstantiated "churn-risk" claim).
2. **Page 2 (`Cycle Discount Timing`)**:
   - Top Banner: `Discount Timing Takeaway` (attributes same-day drops to WA's 2:00 PM FuelWatch lodgement rule and Thursday post-hike cycle timing, with 88 of 146 episodes falling on Thursdays, rather than claiming same-day competitive "lockstep").
   - Slicer: `Brand Tier` (`dim_brand[brand_tier]`).
   - 4 KPI Cards (explicitly labelled for 7-Eleven and non-truncated): `Total Drop Episodes` (`146`), `7-Eleven Median Discount Timing (Days)` (`0.0`), `7-Eleven Drop Follow Rate %` (`100.0%`), `7-Eleven Avg Day 3 Post-Drop Change (cpl)` (`-15.9`).
   - Left Visual: **Discount Timing Following a Market Cycle Drop** clustered bar chart plotting `Median Discount Timing (Days)` and `Mean Discount Timing (Days)` (replaces raw `Average of lag_days`).
   - Right Visual: **Post-Drop Price Trajectory (Day 0 to Day +7)** matrix using `Brand Tier` (renamed from `brand_tier`) -> `Brand` rows and explicit measures `Drop Event Follow Rate %`, `Day 0 Change (cpl)`, `Day +1 Change (cpl)`, `Day +3 Change (cpl)`, `Day +5 Change (cpl)`, `Day +7 Change (cpl)` (replaces raw `Average of day_X_change_cpl`).
3. **Page 3 (`Weekly Anomaly Watchlist`)**:
   - Top Banner: `Watchlist Takeaway`
   - Slicers (clean titles): `Month` (`dim_date[year_month]`), `ISO Week` (`dim_date[week_of_year]`), `Brand Tier` (`dim_brand[brand_tier]`).
   - Left Table: Anchored 7-day `This Week Price (cpl)`, `WoW Price Change (cpl)`, `This Week vs Market (cpl)` (computed over the exact same 7-day window as `This Week Price (cpl)` so all columns align, e.g. Coles Express `-0.3 cpl` for 24-30 Nov 2024 instead of the whole-month `-1.5 cpl`), `Rolling 8-Week Baseline (cpl)`, `Deviation from 8-Week Baseline (cpl)`, and widened `Anomaly Status` column (`Above Baseline (> +2 cpl)` / `Below Baseline (< -2 cpl)` / `Normal Range` / `Inactive in Period`).
   - Right Visual: Market-Adjusted Deviation Bar Chart with `+/- 2.0 cpl` dashed threshold lines and dynamic `Deviation Bar Colour` highlighting. Subtitle describes the `+/- 2.0 cpl` visual watchlist threshold (removes "automated alert" wording).

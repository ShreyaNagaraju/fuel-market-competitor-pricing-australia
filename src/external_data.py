"""Live & external data fetchers: FuelWatch WA RSS/historic CSVs, FRED Brent Crude, and Frankfurter FX."""

from __future__ import annotations

import io
import json
import logging
import os
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from src.config import PipelineConfig, load_parquet, save_parquet
from src.ingestion import aggregate_daily_brand_averages, clean_station_dataframe

logger = logging.getLogger(__name__)

LITRES_PER_BARREL = 158.987
DEFAULT_USER_AGENT = "WA-FuelWatch-Pricing-Analytics/1.0 (https://github.com/ShreyaNagaraju)"

FUELWATCH_RSS_URL = "https://www.fuelwatch.wa.gov.au/fuelwatch/fuelWatchRSS"
FRED_BRENT_CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DCOILBRENTEU"
FRED_BRENT_API_URL = "https://api.stlouisfed.org/fred/series/observations"
FRANKFURTER_FX_URL = "https://api.frankfurter.app"


def _http_get_bytes(url: str, timeout: int = 30) -> bytes:
    """Perform a simple HTTP GET request with a polite User-Agent header."""
    req = urllib.request.Request(url, headers={"User-Agent": DEFAULT_USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def fetch_fuelwatch_live_rss(
    day: str = "today",
    product: int = 1,
    timeout: int = 30,
) -> pd.DataFrame:
    """Fetch WA FuelWatch live daily station prices from the official RSS feed.

    Parameters
    ----------
    day : str
        FuelWatch day parameter: 'today', 'tomorrow' (available after 2:30 PM AWST), or 'yesterday'.
    product : int
        FuelWatch product ID (1 = Unleaded Petrol / ULP).
    """
    params = urllib.parse.urlencode({"Product": product, "Day": day})
    url = f"{FUELWATCH_RSS_URL}?{params}"
    logger.info("Fetching FuelWatch WA RSS feed: %s", url)

    raw_xml = _http_get_bytes(url, timeout=timeout)
    root = ET.fromstring(raw_xml)

    rows: List[Dict[str, object]] = []
    for item in root.findall("./channel/item"):
        pub_date = (item.findtext("date") or "").strip()
        brand = (item.findtext("brand") or "").strip()
        price_str = (item.findtext("price") or "").strip()
        trading_name = (item.findtext("trading-name") or "").strip()
        address = (item.findtext("address") or "").strip()
        location = (item.findtext("location") or "").strip()

        if not pub_date or not brand or not price_str:
            continue

        # Normalise date to DD/MM/YYYY to match historic FuelWatch monthly CSVs
        parsed_dt = pd.to_datetime(pub_date, errors="coerce")
        if pd.isna(parsed_dt):
            continue

        rows.append(
            {
                "PUBLISH_DATE": parsed_dt.strftime("%d/%m/%Y"),
                "TRADING_NAME": trading_name,
                "BRAND_DESCRIPTION": brand,
                "PRODUCT_DESCRIPTION": "ULP" if product == 1 else str(product),
                "PRODUCT_PRICE": price_str,
                "ADDRESS": address,
                "LOCATION": location,
                "AREA_DESCRIPTION": "WA Live RSS",
            }
        )

    df = pd.DataFrame(rows)
    logger.info("Parsed %d station observations from FuelWatch RSS (day=%s)", len(df), day)
    return df


def append_live_fuelwatch_snapshot(
    raw_dir: Path,
    include_tomorrow: bool = True,
    timeout: int = 30,
) -> Path:
    """Fetch today's (and optionally tomorrow's) FuelWatch ULP RSS feed and append to a deduplicated CSV."""
    raw_dir = Path(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    live_csv = raw_dir / "FuelWatchRetail-live-rss.csv"

    frames: List[pd.DataFrame] = []
    if live_csv.exists():
        try:
            frames.append(pd.read_csv(live_csv, dtype=str))
        except Exception as exc:
            logger.warning("Could not read existing live RSS file %s: %s", live_csv, exc)

    days_to_fetch = ["today", "tomorrow"] if include_tomorrow else ["today"]
    for day in days_to_fetch:
        try:
            df_day = fetch_fuelwatch_live_rss(day=day, product=1, timeout=timeout)
            if not df_day.empty:
                frames.append(df_day.astype(str))
        except Exception as exc:
            logger.warning("FuelWatch RSS fetch skipped for day='%s': %s", day, exc)

    if not frames:
        logger.warning("No live FuelWatch observations fetched.")
        return live_csv

    combined = pd.concat(frames, ignore_index=True)
    dedup_cols = ["PUBLISH_DATE", "TRADING_NAME", "BRAND_DESCRIPTION", "PRODUCT_DESCRIPTION"]
    combined = combined.drop_duplicates(subset=[c for c in dedup_cols if c in combined.columns], keep="last")
    combined.to_csv(live_csv, index=False)
    logger.info("Saved %d deduplicated live FuelWatch rows to %s", len(combined), live_csv)
    return live_csv


def fetch_brent_crude_daily(
    start_date: str = "2021-12-01",
    end_date: Optional[str] = None,
    fred_api_key: Optional[str] = None,
    timeout: int = 30,
) -> pd.DataFrame:
    """Fetch daily Europe Brent Crude spot prices (USD/barrel) from FRED (DCOILBRENTEU).

    Uses the public FRED CSV endpoint by default (no API key required), or the JSON API
    if a FRED_API_KEY is provided via argument or environment variable.
    """
    api_key = fred_api_key or os.environ.get("FRED_API_KEY")
    end_str = end_date or date.today().isoformat()

    if api_key:
        params = urllib.parse.urlencode(
            {
                "series_id": "DCOILBRENTEU",
                "api_key": api_key,
                "file_type": "json",
                "observation_start": start_date,
                "observation_end": end_str,
            }
        )
        url = f"{FRED_BRENT_API_URL}?{params}"
        logger.info("Fetching daily Brent Crude from FRED API (%s to %s)", start_date, end_str)
        payload = json.loads(_http_get_bytes(url, timeout=timeout).decode("utf-8"))
        obs = payload.get("observations", [])
        df = pd.DataFrame(obs)[["date", "value"]].rename(columns={"value": "brent_usd_per_bbl"})
    else:
        logger.info("Fetching daily Brent Crude from FRED public CSV (%s to %s)", start_date, end_str)
        raw_csv = _http_get_bytes(FRED_BRENT_CSV_URL, timeout=timeout).decode("utf-8")
        df = pd.read_csv(io.StringIO(raw_csv))
        date_col = df.columns[0]
        val_col = df.columns[1]
        df = df.rename(columns={date_col: "date", val_col: "brent_usd_per_bbl"})

    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.normalize()
    df["brent_usd_per_bbl"] = pd.to_numeric(df["brent_usd_per_bbl"], errors="coerce")
    df = df.dropna(subset=["date"]).sort_values("date")
    df = df[(df["date"] >= pd.to_datetime(start_date)) & (df["date"] <= pd.to_datetime(end_str))]
    return df.reset_index(drop=True)


def fetch_usd_aud_daily(
    start_date: str = "2021-12-01",
    end_date: Optional[str] = None,
    timeout: int = 30,
) -> pd.DataFrame:
    """Fetch daily USD to AUD exchange rates from the free Frankfurter API (ECB reference rates)."""
    end_str = end_date or date.today().isoformat()
    url = f"{FRANKFURTER_FX_URL}/{start_date}..{end_str}?from=USD&to=AUD"
    logger.info("Fetching daily USD/AUD exchange rates from Frankfurter API (%s to %s)", start_date, end_str)

    payload = json.loads(_http_get_bytes(url, timeout=timeout).decode("utf-8"))
    rates = payload.get("rates", {})
    rows = [
        {"date": dt, "usd_to_aud": vals.get("AUD")}
        for dt, vals in sorted(rates.items())
        if isinstance(vals, dict) and "AUD" in vals
    ]
    df = pd.DataFrame(rows)
    if df.empty:
        return pd.DataFrame(columns=["date", "usd_to_aud"])

    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.normalize()
    df["usd_to_aud"] = pd.to_numeric(df["usd_to_aud"], errors="coerce")
    return df.dropna(subset=["date", "usd_to_aud"]).sort_values("date").reset_index(drop=True)


def build_crude_benchmark_dataset(
    start_date: str = "2021-12-01",
    end_date: Optional[str] = None,
    config: Optional[PipelineConfig] = None,
    brent_df: Optional[pd.DataFrame] = None,
    fx_df: Optional[pd.DataFrame] = None,
    save_outputs: bool = True,
) -> pd.DataFrame:
    """Build a contiguous 7-day-a-week Brent Crude benchmark in AUD cents per litre (cpl).

    Weekends and market holidays are forward-filled from the latest trading day so the series
    aligns 1:1 with daily WA FuelWatch retail prices.
    """
    cfg = config or PipelineConfig()
    end_str = end_date or date.today().isoformat()

    raw_brent = brent_df if brent_df is not None else fetch_brent_crude_daily(start_date, end_str)
    raw_fx = fx_df if fx_df is not None else fetch_usd_aud_daily(start_date, end_str)

    calendar = pd.DataFrame(
        {"date": pd.date_range(start=pd.to_datetime(start_date), end=pd.to_datetime(end_str), freq="D")}
    )
    merged = calendar.merge(raw_brent, on="date", how="left").merge(raw_fx, on="date", how="left")
    merged["brent_usd_per_bbl"] = merged["brent_usd_per_bbl"].ffill().bfill()
    merged["usd_to_aud"] = merged["usd_to_aud"].ffill().bfill()

    merged["brent_aud_per_bbl"] = (merged["brent_usd_per_bbl"] * merged["usd_to_aud"]).round(2)
    merged["brent_aud_cpl"] = (merged["brent_aud_per_bbl"] / LITRES_PER_BARREL * 100.0).round(2)
    merged["brent_7d_avg_aud_cpl"] = (
        merged["brent_aud_cpl"].rolling(window=7, min_periods=1).mean().round(2)
    )
    merged["brent_lag_7d_aud_cpl"] = merged["brent_aud_cpl"].shift(7).round(2)
    merged["brent_lag_14d_aud_cpl"] = merged["brent_aud_cpl"].shift(14).round(2)
    merged["brent_daily_change_aud_cpl"] = merged["brent_aud_cpl"].diff().round(2)

    merged["brent_usd_per_bbl"] = merged["brent_usd_per_bbl"].round(2)
    merged["usd_to_aud"] = merged["usd_to_aud"].round(4)

    if save_outputs:
        cfg.processed_dir.mkdir(parents=True, exist_ok=True)
        save_parquet(merged, cfg.brent_crude_parquet_path)
        merged.to_csv(cfg.brent_crude_csv_path, index=False)
        logger.info(
            "Saved Brent Crude AUD benchmark (%d daily rows, %s to %s) to %s",
            len(merged),
            merged["date"].min().date(),
            merged["date"].max().date(),
            cfg.brent_crude_csv_path,
        )

    return merged


def merge_live_rss_into_daily_averages(
    live_frames: List[pd.DataFrame],
    config: Optional[PipelineConfig] = None,
) -> int:
    """Incrementally merge live FuelWatch RSS observations into processed daily brand averages.

    This preserves full multi-year history in CI environments where gitignored `data/raw/`
    monthly CSVs are not present.
    """
    cfg = config or PipelineConfig()
    if not live_frames:
        return 0

    raw_live = pd.concat(live_frames, ignore_index=True)
    cleaned_live = clean_station_dataframe(raw_live, cfg)
    if cleaned_live.empty:
        return 0

    new_daily = aggregate_daily_brand_averages(cleaned_live)
    new_daily["date"] = pd.to_datetime(new_daily["date"]).dt.normalize()

    if cfg.daily_averages_parquet_path.exists():
        existing = load_parquet(cfg.daily_averages_parquet_path)
    elif cfg.daily_averages_csv_path.exists():
        existing = pd.read_csv(cfg.daily_averages_csv_path)
    else:
        existing = pd.DataFrame(columns=new_daily.columns)

    if not existing.empty:
        existing["date"] = pd.to_datetime(existing["date"]).dt.normalize()
        combined = pd.concat([existing, new_daily], ignore_index=True)
        combined = (
            combined.drop_duplicates(subset=["date", "brand_clean"], keep="last")
            .sort_values(["date", "brand_clean"])
            .reset_index(drop=True)
        )
    else:
        combined = new_daily.sort_values(["date", "brand_clean"]).reset_index(drop=True)

    cfg.processed_dir.mkdir(parents=True, exist_ok=True)
    save_parquet(combined, cfg.daily_averages_parquet_path)
    combined.to_csv(cfg.daily_averages_csv_path, index=False)
    logger.info(
        "Incrementally merged %d live brand-day rows into %s (total %d rows through %s)",
        len(new_daily),
        cfg.daily_averages_csv_path,
        len(combined),
        combined["date"].max().date(),
    )
    return len(new_daily)


def run_live_fetch_pipeline(
    config: Optional[PipelineConfig] = None,
    start_date: str = "2021-12-01",
    include_tomorrow: bool = True,
) -> Dict[str, object]:
    """Fetch live FuelWatch WA RSS prices and daily Brent Crude + USD/AUD benchmarks."""
    cfg = config or PipelineConfig()
    days_to_fetch = ["today", "tomorrow"] if include_tomorrow else ["today"]
    live_frames: List[pd.DataFrame] = []
    for day in days_to_fetch:
        try:
            df_day = fetch_fuelwatch_live_rss(day=day, product=1)
            if not df_day.empty:
                live_frames.append(df_day)
        except Exception as exc:
            logger.warning("FuelWatch RSS fetch skipped for day='%s': %s", day, exc)

    # Save raw snapshot locally if raw_dir is writable, and incrementally merge into processed history
    live_csv = append_live_fuelwatch_snapshot(cfg.raw_dir, include_tomorrow=include_tomorrow)
    merged_rows = merge_live_rss_into_daily_averages(live_frames, cfg)

    crude_df = build_crude_benchmark_dataset(start_date=start_date, config=cfg, save_outputs=True)
    return {
        "live_fuelwatch_csv": live_csv,
        "live_brand_day_rows_merged": merged_rows,
        "crude_rows": len(crude_df),
        "crude_latest_date": str(crude_df["date"].max().date()) if not crude_df.empty else None,
        "crude_latest_aud_cpl": float(crude_df["brent_aud_cpl"].iloc[-1]) if not crude_df.empty else None,
    }

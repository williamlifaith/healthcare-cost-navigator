import pandas as pd
import asyncio
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from .database import DATABASE_URL
from .models import Base, Provider, Rating, ZipCode
import random
import hashlib

# Built-in ZIP → lat/lon mapping (extend as needed)
ZIP_LATLON: dict[str, tuple[float, float]] = {
    "36301": (31.2000, -85.4000),
    "10001": (40.7506, -73.9970),
    "10032": (40.8400, -73.9400),
    "11201": (40.6957, -73.9890),
    "94103": (37.7725, -122.4091),
    "90001": (33.9731, -118.2487),
    "30301": (33.7525, -84.3915),
    "60601": (41.8853, -87.6229),
    "19103": (39.9523, -75.1720),
    "77002": (29.7560, -95.3621),
}

def norm_zip(z: object) -> str | None:
    """Normalize ZIP to 5-digit string."""
    if z is None or (isinstance(z, float) and pd.isna(z)):
        return None
    s = str(z).strip()
    digits = ''.join(ch for ch in s if ch.isdigit())
    if len(digits) >= 5:
        return digits[:5]
    if 1 <= len(digits) < 5:
        return digits.zfill(5)
    return None

def _mock_lat_lng_for_zip(zip_code: str) -> tuple[float, float]:
    """Generate deterministic pseudo lat/lon for demo if not found in map."""
    h = hashlib.md5(zip_code.encode()).hexdigest()
    lat = 24.396308 + (int(h[:8], 16) % 1000) * (49.384358 - 24.396308) / 1000.0
    lng = -124.848974 + (int(h[8:16], 16) % 1000) * (-66.885444 - (-124.848974)) / 1000.0
    return (round(lat, 6), round(lng, 6))

async def load_data(prices_file: str, zip_file: str | None = None, limit: int | None = None):
    engine = create_async_engine(DATABASE_URL, echo=False, future=True)
    Session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    try:
        prices = pd.read_csv(prices_file, low_memory=False)
    except UnicodeDecodeError:
        prices = pd.read_csv(prices_file, encoding='latin-1', low_memory=False)
    if limit:
        prices = prices.head(int(limit))

    print(f"ETL: read {prices_file}, rows: {len(prices)}")

    col_map_variants = {
        'provider_id': ['provider_id', 'prvdr_id', 'Rndrng_Prvdr_CCN', 'Provider_ID'],
        'provider_name': ['provider_name', 'prvdr_name', 'Rndrng_Prvdr_Org_Name', 'Provider_Name'],
        'provider_city': ['provider_city', 'city', 'Rndrng_Prvdr_City'],
        # prefer the state abbreviation variant before the street field
        'provider_state': ['provider_state', 'state', 'Rndrng_Prvdr_State_Abrvtn', 'Rndrng_Prvdr_St'],
        'provider_zip_code': ['provider_zip_code', 'zip_code', 'provider_zip', 'Rndrng_Prvdr_Zip5', 'zip5'],
        # keep DRG description separate from numeric code
        'ms_drg_definition': ['ms_drg_definition', 'drg', 'DRG_Desc'],
        'drg_code': ['drg_code', 'drg_cd', 'DRG_Cd', 'DRG_Cd'],
        'total_discharges': ['total_discharges', 'tot_dschrgs', 'Tot_Dschrgs'],
        'average_covered_charges': ['average_covered_charges', 'avg_submtd_cvrd_chrg', 'Avg_Submtd_Cvrd_Chrg'],
        'average_total_payments': ['average_total_payments', 'avg_tot_pymt_amt', 'Avg_Tot_Pymt_Amt'],
        'average_medicare_payments': ['average_medicare_payments', 'avg_mdcr_pymt_amt', 'Avg_Mdcr_Pymt_Amt'],
    }

    rename_map = {}
    lower_cols = {c.lower(): c for c in prices.columns}
    for canon, variants in col_map_variants.items():
        for v in variants:
            if v.lower() in lower_cols:
                rename_map[lower_cols[v.lower()]] = canon
                break
    if rename_map:
        prices = prices.rename(columns=rename_map)
    print(f"ETL: applied rename map: {rename_map}")

    if 'provider_zip_code' in prices.columns:
        prices['provider_zip_code'] = prices['provider_zip_code'].apply(norm_zip)
    else:
        prices['provider_zip_code'] = None

    zip_map: dict[str, tuple[float, float]] = {}
    if zip_file:
        try:
            zips = pd.read_csv(zip_file, dtype={'zip': str})
            zips['zip'] = zips['zip'].apply(norm_zip)
            zips = zips.dropna(subset=['zip', 'lat', 'lng'])
            file_map = {str(r['zip']): (float(r['lat']), float(r['lng'])) for _, r in zips.iterrows()}
            zip_map.update(file_map)
            print(f"ETL: loaded {len(file_map)} zips from {zip_file}")
        except Exception as e:
            print(f"ETL: failed reading {zip_file}, fallback to built-ins. error={e}")

    zip_map = {**ZIP_LATLON, **zip_map}

    async with Session() as session:
        providers_map: dict[int, Provider] = {}
        inserted = 0
        skipped = 0

        for _, row in prices.iterrows():
            raw_pid = row.get('provider_id')
            try:
                if raw_pid is None or (isinstance(raw_pid, float) and pd.isna(raw_pid)):
                    raise ValueError('missing provider_id')
                provider_id = int(str(raw_pid).strip())
            except Exception:
                skipped += 1
                continue

            if provider_id in providers_map:
                continue

            try:
                provider_zip = norm_zip(row.get('provider_zip_code'))
                # Prefer a numeric DRG code field if present and include it in the stored ms_drg_definition
                raw_code = row.get('drg_code') or row.get('DRG_Cd') or row.get('drg')
                code_str = None
                if raw_code is not None and not (isinstance(raw_code, float) and pd.isna(raw_code)):
                    try:
                        code_int = int(float(str(raw_code).strip()))
                        # format with leading zeros to 3 digits (common DRG formatting)
                        code_str = f"{code_int:03d}"
                    except Exception:
                        code_str = str(raw_code).strip()

                desc = str(row.get('ms_drg_definition', '') or '').strip()
                # If no explicit code field, try to extract a leading numeric DRG from description
                if not code_str and desc:
                    import re
                    m = re.search(r"\b(\d{1,3})\b", desc)
                    if m:
                        try:
                            code_int = int(m.group(1))
                            code_str = f"{code_int:03d}"
                        except Exception:
                            pass
                if code_str:
                    if desc:
                        ms_drg_stored = f"{code_str} - {desc}"
                    else:
                        ms_drg_stored = code_str
                else:
                    ms_drg_stored = desc

                provider = Provider(
                    provider_id=provider_id,
                    provider_name=str(row.get('provider_name', '') or '').strip(),
                    provider_city=str(row.get('provider_city', '') or '').strip(),
                    provider_state=str(row.get('provider_state', '') or '').strip(),
                    provider_zip_code=provider_zip or "",
                    ms_drg_definition=ms_drg_stored,
                    total_discharges=int(row.get('total_discharges') or 0),
                    average_covered_charges=float(row.get('average_covered_charges') or 0.0),
                    average_total_payments=float(row.get('average_total_payments') or 0.0),
                    average_medicare_payments=float(row.get('average_medicare_payments') or 0.0),
                )
                providers_map[provider_id] = provider
                inserted += 1
            except Exception:
                skipped += 1
                continue

        if providers_map:
            session.add_all(list(providers_map.values()))
            ratings = [Rating(provider_id=pid, rating=random.randint(1, 10)) for pid in providers_map.keys()]
            session.add_all(ratings)

        unique_zips = set(z for z in prices.get('provider_zip_code', pd.Series(dtype=str)).unique() if isinstance(z, str) and z)
        for z in unique_zips:
            if z in zip_map:
                lat, lng = zip_map[z]
            else:
                lat, lng = _mock_lat_lng_for_zip(z)
            session.add(ZipCode(zip=z, lat=lat, lng=lng))

        await session.commit()

    await engine.dispose()
    print(f"ETL complete: {inserted} providers, {skipped} skipped, {len(unique_zips)} zips")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--prices", required=True)
    parser.add_argument("--zip-latlon", required=False)
    parser.add_argument("--limit", required=False, type=int)
    args = parser.parse_args()
    asyncio.run(load_data(args.prices, args.zip_latlon, args.limit))
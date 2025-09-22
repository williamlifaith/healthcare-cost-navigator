from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.future import select
from sqlalchemy import or_, func
import re
from sqlalchemy.ext.asyncio import AsyncSession
from ..models import Provider, Rating, ZipCode
from ..schemas import ProviderOut
from app.database import async_session
from app.utils import haversine
from typing import List

router = APIRouter()


async def get_db():
    async with async_session() as session:
        yield session


@router.get("/", response_model=List[ProviderOut])
async def search_providers(drg: str | None = None, zip: str | None = None, radius_km: float = 40, limit: int = 50, db: AsyncSession = Depends(get_db)):
    """Search providers that match a DRG and fall within a radius (km) of a ZIP code.

    - drg: substring matched case-insensitively against ms_drg_definition
    - zip: center zip code (must exist in zip_codes table)
    - radius_km: radius in kilometers
    - limit: max returned providers
    """
    # Get center lat/lng for provided zip code (zip is required for spatial filtering)
    if not zip:
        raise HTTPException(status_code=400, detail="query parameter 'zip' is required")

    zip_stmt = select(ZipCode).where(ZipCode.zip == str(zip))
    zip_res = await db.execute(zip_stmt)
    center = zip_res.scalars().first()
    if not center:
        raise HTTPException(status_code=404, detail=f"Zip code {zip} not found in database")

    # Build base statement joining providers, ratings and zip coordinates
    stmt = select(Provider, Rating.rating, ZipCode.lat, ZipCode.lng).join(
        Rating, Provider.provider_id == Rating.provider_id
    ).join(ZipCode, Provider.provider_zip_code == ZipCode.zip)

    # If a DRG is provided, add DRG-matching conditions; otherwise return all providers near the ZIP
    if drg:
        # Build DRG match variants to handle leading zeros / numeric fields in CSV
        drg_variants = {drg}
        digits = ''.join(ch for ch in drg if ch.isdigit())
        if digits:
            nozero = digits.lstrip('0') or digits
            drg_variants.add(digits)
            drg_variants.add(nozero)
            try:
                drg_variants.add(f"{int(digits):03d}")
            except Exception:
                pass

        # Build list of ilike expressions for textual matches
        text_matchers = [Provider.ms_drg_definition.ilike(f"%{v}%") for v in drg_variants]
        # Also add a numeric-match using regexp_replace to strip non-digits and match digits
        numeric_matchers = []
        numeric_variants = {v for v in drg_variants if any(ch.isdigit() for ch in v)}
        for v in numeric_variants:
            numeric_matchers.append(func.regexp_replace(Provider.ms_drg_definition, '\\D', '', 'g').ilike(f"%{v}%"))

        where_clause = or_(*(text_matchers + numeric_matchers))
        stmt = stmt.where(where_clause)
    result = await db.execute(stmt)
    rows = result.all()

    # Compute distance and filter by radius
    output = []
    for p, rating, lat, lng in rows:
        try:
            dist = haversine(center.lng, center.lat, lng, lat)
        except Exception:
            dist = None
        if dist is None:
            continue
        if dist <= float(radius_km):
            output.append({
                "provider_id": p.provider_id,
                "provider_name": p.provider_name,
                "provider_city": p.provider_city,
                "provider_state": p.provider_state,
                "provider_zip_code": p.provider_zip_code,
                "ms_drg_definition": p.ms_drg_definition,
                "average_covered_charges": p.average_covered_charges,
                "rating": rating,
                "distance_km": round(dist, 2)
            })

    # Sort by cost ascending and apply limit
    sorted_out = sorted(output, key=lambda x: (x["average_covered_charges"] if x["average_covered_charges"] is not None else float('inf')))
    return sorted_out[: int(limit)]
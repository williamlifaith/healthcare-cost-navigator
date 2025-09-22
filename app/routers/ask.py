from fastapi import APIRouter, HTTPException, Depends
import logging
from ..schemas import AskRequest
import os
from typing import Any
from app.database import async_session
from sqlalchemy.future import select
from sqlalchemy.ext.asyncio import AsyncSession
from ..models import Provider, Rating, ZipCode
import re

router = APIRouter()
logger = logging.getLogger(__name__)


async def get_db():
    async with async_session() as session:
        yield session


def _simple_parse(question: str) -> dict[str, Any] | None:
    """Fallback NL parser for simple patterns.

    Recognizes phrases like:
      - cheapest for DRG 470 within 25 miles of 10001
      - best ratings for heart surgery near 10032
    Returns an intent dict or None if not recognized.
    """
    q = question.lower()
    # cheapest pattern
    m = re.search(r"cheapest.*drg\s*(\d+)\s*.*(?:within|in)\s*(\d+)\s*(?:miles|km)?\s*of\s*(\d{5})", q)
    if m:
        return {"type": "cheapest", "drg": m.group(1), "radius_miles": float(m.group(2)), "zip": m.group(3)}
    m2 = re.search(r"best.*rating.*(?:for)?\s*([\w\s]+)\s*(?:near|in)\s*(\d{5})", q)
    if m2:
        return {"type": "best_rating", "term": m2.group(1).strip(), "zip": m2.group(2)}
    return None


async def _query_cheapest(db: AsyncSession, drg: str, zip_code: str, radius_km: float = 40):
    # find center
    zip_stmt = select(ZipCode).where(ZipCode.zip == str(zip_code))
    zres = await db.execute(zip_stmt)
    center = zres.scalars().first()
    if not center:
        raise HTTPException(status_code=404, detail=f"Zip {zip_code} not found")

    stmt = select(Provider, Rating.rating, ZipCode.lat, ZipCode.lng).join(
        Rating, Provider.provider_id == Rating.provider_id
    ).join(ZipCode, Provider.provider_zip_code == ZipCode.zip).where(
        Provider.ms_drg_definition.ilike(f"%{drg}%")
    )
    res = await db.execute(stmt)
    rows = res.all()
    best = None
    for p, rating, lat, lng in rows:
        from app.utils import haversine
        try:
            dist = haversine(center.lng, center.lat, lng, lat)
        except Exception:
            continue
        if dist <= radius_km:
            if best is None or (p.average_covered_charges or float('inf')) < (best[0].average_covered_charges or float('inf')):
                best = (p, rating, dist)
    if not best:
        return {"answer": "No providers found for that DRG in the requested radius."}
    p, rating, dist = best
    return {"answer": f"{p.provider_name} (rating: {rating}/10) — estimated cost ${p.average_covered_charges:,} — {round(dist,1)} km away"}


@router.post("/")
async def ask_question(req: AskRequest, db: AsyncSession = Depends(get_db)):
    try:
        q = req.question.strip()

        # Try OpenAI if API key present
        openai_key = os.getenv("OPENAI_API_KEY")
        parsed = None
        if openai_key:
            try:
                # Minimal OpenAI usage to map NL to a simple JSON intent
                import openai
                openai.api_key = openai_key
                prompt = (
                    "Extract intent as JSON from the question. Return one of: 'cheapest' or 'best_rating' with fields.\n"
                    "If you can't map, return {}.\n\nQuestion: '" + q + "'\n\nJSON:"
                )
                resp = openai.Completion.create(model="text-davinci-003", prompt=prompt, max_tokens=150, temperature=0)
                text = resp.choices[0].text.strip()
                # naive extraction of JSON inside the response
                import json
                try:
                    parsed = json.loads(text)
                except Exception:
                    # ignore and fallback
                    parsed = None
            except Exception:
                parsed = None

        # Fallback simple parse
        if not parsed:
            parsed = _simple_parse(q)

        if not parsed:
            return {"answer": "I can only help with hospital pricing and quality information. Please ask about procedures, DRG codes, or hospitals."}

        # Handle parsed intents
        if parsed.get("type") == "cheapest":
            drg = parsed.get("drg")
            zip_code = parsed.get("zip")
            # radius may be in miles; convert to km (approx 1 mile = 1.60934 km)
            radius_km = float(parsed.get("radius_miles", 40)) * 1.60934
            return await _query_cheapest(db, drg, zip_code, radius_km=radius_km)

        if parsed.get("type") == "best_rating":
            term = parsed.get("term")
            zip_code = parsed.get("zip")
            # simple implementation: find providers matching term in ms_drg_definition near zip
            from app.utils import haversine
            zip_stmt = select(ZipCode).where(ZipCode.zip == str(zip_code))
            zres = await db.execute(zip_stmt)
            center = zres.scalars().first()
            if not center:
                raise HTTPException(status_code=404, detail=f"Zip {zip_code} not found")
            stmt = select(Provider, Rating.rating, ZipCode.lat, ZipCode.lng).join(
                Rating, Provider.provider_id == Rating.provider_id
            ).join(ZipCode, Provider.provider_zip_code == ZipCode.zip).where(
                Provider.ms_drg_definition.ilike(f"%{term}%")
            )
            res = await db.execute(stmt)
            rows = res.all()
            candidates = []
            for p, rating, lat, lng in rows:
                try:
                    dist = haversine(center.lng, center.lat, lng, lat)
                except Exception:
                    continue
                if dist <= 40 * 1.60934:
                    candidates.append((p, rating, dist))
            candidates.sort(key=lambda x: (-(x[1] or 0), x[0].average_covered_charges or float('inf')))
            if not candidates:
                return {"answer": "No providers found matching that term in the vicinity."}
            top = candidates[:5]
            return {"answer": [f"{p.provider_name} (rating: {rating}/10) — ${p.average_covered_charges:,} — {round(dist,1)} km" for p, rating, dist in top]}

        return {"answer": "I couldn't understand your question. I help with cheapest/best hospitals for DRGs and similar cost/quality queries."}
    except Exception as exc:
        # Ensure we always return JSON and log the underlying error for debugging
        logger.exception("Unhandled error in /ask handler")
        raise HTTPException(status_code=500, detail=f"Internal server error: {exc}")
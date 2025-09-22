"""Create DB tables using SQLAlchemy metadata (safe create_all, no drop).

Usage: python scripts/db_init.py
"""
import asyncio
import sys
sys.path.append('.')
from app.database import engine
from app.models import Base


async def main():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


if __name__ == '__main__':
    asyncio.run(main())

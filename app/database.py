import os
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

# Prefer an explicit DATABASE_URL (set in docker-compose), but fall back to
# individual DB_* or POSTGRES_* environment variables for flexibility.
DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
	user = os.getenv("DB_USER") or os.getenv("POSTGRES_USER") or "postgres"
	password = os.getenv("DB_PASSWORD") or os.getenv("POSTGRES_PASSWORD") or ""
	host = os.getenv("DB_HOST") or os.getenv("POSTGRES_HOST") or "localhost"
	port = os.getenv("DB_PORT") or os.getenv("POSTGRES_PORT") or "5432"
	db = os.getenv("DB_NAME") or os.getenv("POSTGRES_DB") or "postgres"
	if password:
		DATABASE_URL = f"postgresql+asyncpg://{user}:{password}@{host}:{port}/{db}"
	else:
		DATABASE_URL = f"postgresql+asyncpg://{user}@{host}:{port}/{db}"

engine = create_async_engine(DATABASE_URL, echo=False, future=True)
async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
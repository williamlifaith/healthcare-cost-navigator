import asyncio
import sys
import pytest
from fastapi.testclient import TestClient

sys.path.append('/Users/williaml/Outfox/healthcare-cost-navigator')

from app.main import app
from app.models import Base, Provider, Rating, ZipCode
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool


@pytest.fixture
def in_memory_db():
    # Use a synchronous in-memory sqlite for simple tests; adapt code paths by
    # creating tables and inserting sample rows. The app's async session isn't used here,
    # so we'll monkeypatch endpoints in runtime tests if needed.
    engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    s = Session()
    # Add sample zip
    s.add(ZipCode(zip='10001', lat=40.750742, lng=-73.99653))
    # Add sample provider
    p = Provider(provider_id=1, provider_name='Test Hospital', provider_city='NY', provider_state='NY', provider_zip_code='10001', ms_drg_definition='470 – Major Joint Replacement', total_discharges=10, average_covered_charges=10000.0, average_total_payments=2000.0, average_medicare_payments=1500.0)
    s.add(p)
    s.add(Rating(provider_id=1, rating=8))
    s.commit()
    yield s
    s.close()


def test_root():
    client = TestClient(app)
    r = client.get('/')
    assert r.status_code == 200

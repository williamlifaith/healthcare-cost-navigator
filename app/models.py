from sqlalchemy import Column, Integer, String, Float, ForeignKey
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()

class Provider(Base):
    __tablename__ = "providers"
    provider_id = Column(Integer, primary_key=True)
    provider_name = Column(String)
    provider_city = Column(String)
    provider_state = Column(String)
    provider_zip_code = Column(String)
    ms_drg_definition = Column(String)
    total_discharges = Column(Integer)
    average_covered_charges = Column(Float)
    average_total_payments = Column(Float)
    average_medicare_payments = Column(Float)
    ratings = relationship("Rating", back_populates="provider")

class Rating(Base):
    __tablename__ = "ratings"
    id = Column(Integer, primary_key=True)
    provider_id = Column(Integer, ForeignKey("providers.provider_id"))
    rating = Column(Integer)
    provider = relationship("Provider", back_populates="ratings")

class ZipCode(Base):
    __tablename__ = "zip_codes"
    zip = Column(String, primary_key=True)
    lat = Column(Float)
    lng = Column(Float)
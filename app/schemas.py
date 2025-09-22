from pydantic import BaseModel

class ProviderOut(BaseModel):
    provider_id: int
    provider_name: str
    provider_city: str
    provider_state: str
    provider_zip_code: str
    ms_drg_definition: str
    average_covered_charges: float
    rating: int | None
    distance_km: float | None
    class Config:
        orm_mode = True

class AskRequest(BaseModel):
    question: str
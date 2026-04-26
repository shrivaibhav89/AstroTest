from pydantic import BaseModel, Field


class KundaliRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    time: str = Field(pattern=r"^\d{2}:\d{2}$")
    place: str = Field(min_length=1, max_length=120)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    timezone_offset: float = Field(default=5.5, ge=-12, le=14)
    forecast_year: int | None = Field(default=None, ge=1900, le=2100)


class KundaliChatRequest(BaseModel):
    kundali: KundaliRequest
    question: str = Field(min_length=2, max_length=500)

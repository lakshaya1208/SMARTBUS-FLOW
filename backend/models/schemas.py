"""Pydantic response models."""
from typing import Literal, Optional

from pydantic import BaseModel, Field

Level = Literal["Low", "Moderate", "High"]


class Health(BaseModel):
    status: str
    framework: str
    database: str
    data_label: str


class Bus(BaseModel):
    id: str
    route_id: str
    route_name: str
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    speed_kmh: float = Field(ge=0)
    passengers: int = Field(ge=0)
    capacity: int
    status: Literal["moving", "at_stop", "at_signal", "layover"]
    delay_min: float
    destination: str
    next_stop: str
    eta_next_stop_min: float
    eta_destination_min: float
    congestion: Level
    segment_name: str
    bunching_risk: Literal["Low", "Medium", "High"]
    priority_level: Literal["Normal", "Moderate", "High"]
    priority_score: float = Field(ge=0, le=100)
    signal_idle_min: float
    eco: list[str]


class BusList(BaseModel):
    sim_time: str
    data_label: str = "SIMULATED"
    summary: dict
    buses: list[Bus]


class Route(BaseModel):
    id: str
    name: str
    color: str
    length_km: float
    stop_ids: list[str]
    coordinates: list[list[float]]
    signals: list[dict]


class Stop(BaseModel):
    id: str
    name: str
    lat: float
    lon: float
    routes: list[str]


class EtaResponse(BaseModel):
    sim_time: str
    data_label: str = "SIMULATED"
    predictions: list[dict]
    observed_arrivals: list[dict]
    live_error: Optional[dict]
    evaluation: dict


class CongestionResponse(BaseModel):
    sim_time: str
    data_label: str = "SIMULATED"
    segments: list[dict]
    history: list[dict]
    evaluation: dict


class BunchingResponse(BaseModel):
    sim_time: str
    data_label: str = "SIMULATED"
    pairs: list[dict]
    evaluation: dict


class PriorityResponse(BaseModel):
    sim_time: str
    notice: str
    evaluations: list[dict]
    decisions: list[dict]
    signals: list[dict]
    rules: dict


class SustainabilityResponse(BaseModel):
    sim_time: str
    label: str
    comparison: dict
    history: list[dict]
    experiment: Optional[dict]
    assumptions: list[dict]
    formulas: list[str]
    limitations: list[str]


class SimStatus(BaseModel):
    running: bool
    sim_time: str
    ticks: int
    tick_sim_seconds: int
    tick_real_seconds: float
    buses: int
    routes: int
    last_error: Optional[str]
    data_label: str


class SimAction(BaseModel):
    changed: bool
    status: SimStatus


class Recommendations(BaseModel):
    sim_time: str
    items: list[dict]


class LivePositionIn(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    speed_kmh: Optional[float] = Field(default=None, ge=0, le=200)
    accuracy_m: Optional[float] = Field(default=None, ge=0)
    passengers: Optional[int] = Field(default=None, ge=0, le=200)
    timestamp: Optional[float] = None
    device_id: str = Field(default="phone-1", min_length=1, max_length=40)


class LiveDestinationIn(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    name: str = Field(default="Destination", max_length=60)


class LiveState(BaseModel):
    label: str
    status: str
    points: int
    age_s: Optional[float]
    distance_km: float
    last: Optional[dict]
    trail: list[list[float]]
    destination: Optional[dict]
    arrived: bool
    latest_prediction: Optional[dict]
    distance_to_destination_m: Optional[int]
    validation: Optional[dict]
    assumptions: list[str]

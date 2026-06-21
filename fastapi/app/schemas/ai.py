from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, model_validator


# ─── Request models ───────────────────────────────────────────────────────────

class TargetWindow(BaseModel):
    start: str
    end: str
    slot_unit: str = "hour"
    slot_count: int = 24
    slot_definition: str = ""


class DemandPastHourly(BaseModel):
    tm: str
    station_name: str
    slot_start: Any
    slot_end: Any
    demand_kwh: float


class WeatherHourly(BaseModel):
    tm: Optional[str] = None
    tmef: Optional[str] = None
    tmp: Optional[float] = None
    uuu: Optional[float] = None
    vvv: Optional[float] = None
    vec: Optional[float] = None
    wsd: Optional[float] = None
    sky: Optional[float] = None
    pty: Optional[float] = None
    pop: Optional[float] = None
    wav: Optional[float] = None
    pcp: Optional[str] = None
    reh: Optional[float] = None
    sno: Optional[str] = None

    @model_validator(mode="before")
    @classmethod
    def normalize(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        if "timestamp" in data:
            if "tm" not in data:
                data["tm"] = data["timestamp"]
            if "tmef" not in data:
                data["tmef"] = data["timestamp"]
        upper_to_lower = {
            "TMP": "tmp", "UUU": "uuu", "VVV": "vvv", "VEC": "vec",
            "WSD": "wsd", "SKY": "sky", "PTY": "pty", "POP": "pop",
            "WAV": "wav", "PCP": "pcp", "REH": "reh", "SNO": "sno",
        }
        for upper, lower in upper_to_lower.items():
            if upper in data and lower not in data:
                val = data[upper]
                if lower in ("pcp", "sno") and not isinstance(val, str):
                    val = str(val) if val is not None else None
                data[lower] = val
        return data


class PvPastHourly(BaseModel):
    tm: str
    slot_start: Any
    slot_end: Any
    gen_kwh: float


class TouPriceHourly(BaseModel):
    slot: int
    time_start: str
    time_end: str
    tou_level: str
    price_krw_per_kwh: float


class GridConstraints(BaseModel):
    peak_limit_kw: float = 500.0
    cluster_grid_limit_kw: float = 500.0
    station_grid_limit_kw: float = 120.0


class EssConstraints(BaseModel):
    ess_max_discharge_kw: float = 50.0
    ess_max_charge_kw: float = 50.0
    ess_capacity_kwh_per_station: float = 100.0
    ess_min_soc: float = 0.1
    ess_max_soc: float = 0.9
    round_trip_efficiency: float = 0.85


class TransferTopology(BaseModel):
    transfer_capacity_kw_matrix_5x5: List[List[float]] = Field(default_factory=list)
    transfer_enabled: bool = True
    transfer_loss_rate_matrix_5x5: List[List[float]] = Field(default_factory=list)
    station_order: List[Any] = Field(default_factory=list)
    adjacency_matrix_5x5: List[List[int]] = Field(default_factory=list)


class AiRequest(BaseModel):
    request_id: str
    request_timestamp: Optional[str] = None
    schedule_target_date: str
    schedule_horizon_hours: int = 24
    target_window: Optional[TargetWindow] = None
    demand_past_demand_hourly: List[DemandPastHourly] = Field(default_factory=list)
    demand_past_weather_hourly: List[WeatherHourly] = Field(default_factory=list)
    demand_forecast_short_term_hourly: List[WeatherHourly] = Field(default_factory=list)
    pv_past_generation_hourly: List[PvPastHourly] = Field(default_factory=list)
    pv_past_weather_hourly: List[WeatherHourly] = Field(default_factory=list)
    pv_forecast_short_term_hourly: List[WeatherHourly] = Field(default_factory=list)
    station_current_states: List[Dict[str, Any]] = Field(default_factory=list)
    tou_price_hourly: List[TouPriceHourly] = Field(default_factory=list)
    grid_constraints: GridConstraints = Field(default_factory=GridConstraints)
    ess_constraints: EssConstraints = Field(default_factory=EssConstraints)
    transfer_topology: TransferTopology = Field(default_factory=TransferTopology)


# ─── Response models ──────────────────────────────────────────────────────────

class Transfer(BaseModel):
    targetStationId: int
    power: float


class HourlyPlan(BaseModel):
    hour: int
    essMode: str
    essPower: float
    gridUsage: float
    pvPriority: float
    transfer: List[Transfer] = Field(default_factory=list)


class StationSchedule(BaseModel):
    station_id: str
    hourly_plan: List[HourlyPlan] = Field(default_factory=list)


class Status(BaseModel):
    is_success: bool
    error_code: int
    message: str


class AiResponse(BaseModel):
    request_id: str
    timestamp: str
    status: Status
    station_day_ahead_schedule: List[StationSchedule] = Field(default_factory=list)

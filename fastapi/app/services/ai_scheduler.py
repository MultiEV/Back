from datetime import datetime, timezone

from app.schemas.ai import AiRequest, AiResponse, HourlyPlan, StationSchedule, Status


def build_day_ahead_schedule(data: AiRequest) -> AiResponse:
    horizon = max(1, min(data.schedule_horizon_hours, 24))
    ess = data.ess_constraints
    soc_min = ess.ess_min_soc
    soc_max = ess.ess_max_soc

    # station 목록: station_current_states 우선, 없으면 demand 데이터에서 추출
    if data.station_current_states:
        stations = data.station_current_states
        station_ids = [str(s.get("station_name", s.get("station_id", i))) for i, s in enumerate(stations)]
        soc_map = {str(s.get("station_name", s.get("station_id", i))): s.get("soc", 0.5) for i, s in enumerate(stations)}
    else:
        station_ids = sorted({row.station_name for row in data.demand_past_demand_hourly})
        soc_map = {sid: 0.5 for sid in station_ids}

    station_schedules: list[StationSchedule] = []

    for station_id in station_ids:
        soc = soc_map.get(station_id, 0.5)
        plans: list[HourlyPlan] = []

        for hour in range(horizon):
            need_charge = soc < 0.35
            ess_mode = "charge" if need_charge else "discharge"
            max_power = ess.ess_max_charge_kw if need_charge else ess.ess_max_discharge_kw
            ess_power = round(min(max_power, 5.0), 2)
            grid_usage = round(ess_power if ess_mode == "charge" else 0.0, 2)

            plans.append(
                HourlyPlan(
                    hour=hour,
                    essMode=ess_mode,
                    essPower=ess_power,
                    gridUsage=grid_usage,
                    pvPriority=0.4,
                    transfer=[],
                )
            )
            if ess_mode == "charge":
                soc = min(soc_max, soc + 0.01)
            else:
                soc = max(soc_min, soc - 0.01)

        station_schedules.append(StationSchedule(station_id=station_id, hourly_plan=plans))

    return AiResponse(
        request_id=data.request_id,
        timestamp=datetime.now(timezone.utc).isoformat(),
        status=Status(is_success=True, error_code=0, message="AI scheduling completed"),
        station_day_ahead_schedule=station_schedules,
    )

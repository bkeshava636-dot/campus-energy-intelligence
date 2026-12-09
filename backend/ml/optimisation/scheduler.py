"""
Solar & Tariff-Aware Equipment Scheduling Engine using Google OR-Tools.
Outputs operating window recommendations ONLY; never actuates physical equipment.
"""

from __future__ import annotations

from datetime import time
from typing import Dict, List

from ortools.sat.python import cp_model


def optimise_flexible_schedule(
    base_demand_kw: List[float],
    solar_kw: List[float],
    tariff_inr: List[float],
    appliance_power_kw: float,
    required_hours: int = 2,
    allowed_start_hour: int = 6,
    allowed_end_hour: int = 22,
    max_capacity_kw: float = 35.0,
    require_contiguous: bool = True,
) -> Dict[str, object]:
    """
    Finds the optimal operating hours for a flexible load (e.g., Water Pump A)
    minimising net grid import cost:
        sum_t tariff[t] * max(0, base_demand[t] + x[t]*P_app - solar[t])
    """
    if allowed_end_hour - allowed_start_hour < required_hours:
        raise ValueError("Allowed operating window is shorter than required_hours.")

    horizon = 24
    scale = 100  # integer scaling for CP-SAT

    model = cp_model.CpModel()
    x = [model.NewBoolVar(f"run_{t}") for t in range(horizon)]
    net_grid = [model.NewIntVar(0, 100000, f"grid_{t}") for t in range(horizon)]

    # Required run duration
    model.Add(sum(x) == required_hours)

    # Contiguous block constraint: at most 1 start transition (0 -> 1)
    if require_contiguous and required_hours > 1:
        starts = [model.NewBoolVar(f"start_{t}") for t in range(horizon)]
        model.Add(starts[0] == x[0])
        for t in range(1, horizon):
            model.Add(starts[t] >= x[t] - x[t - 1])
        model.Add(sum(starts) <= 1)

    # Permitted operating window & building capacity constraints
    for t in range(horizon):
        if t < allowed_start_hour or t >= allowed_end_hour:
            model.Add(x[t] == 0)

        base_scaled = int(round(base_demand_kw[t] * scale))
        solar_scaled = int(round(solar_kw[t] * scale))
        app_scaled = int(round(appliance_power_kw * scale))
        cap_scaled = int(round(max_capacity_kw * scale))

        model.Add(base_scaled + x[t] * app_scaled <= cap_scaled)
        model.Add(net_grid[t] >= base_scaled + x[t] * app_scaled - solar_scaled)

    # Minimise net grid electricity cost, with a tiny tie-breaker preferring higher solar margin
    cost_terms = [
        net_grid[t] * int(round(tariff_inr[t] * 1000)) - x[t] * int(round(solar_kw[t] * 10))
        for t in range(horizon)
    ]
    model.Minimize(sum(cost_terms))

    solver = cp_model.CpSolver()
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise RuntimeError("No feasible operating schedule found under given constraints.")

    chosen_hours = [t for t in range(horizon) if solver.Value(x[t]) == 1]

    # Compare against baseline (e.g., running at evening/start of allowed window)
    baseline_hours = list(range(max(allowed_start_hour, 18), min(24, max(allowed_start_hour, 18) + required_hours)))
    if len(baseline_hours) < required_hours:
        baseline_hours = list(range(allowed_start_hour, allowed_start_hour + required_hours))

    def _calc_cost(hours: List[int]) -> float:
        total = 0.0
        hour_set = set(hours)
        for t in range(horizon):
            load = base_demand_kw[t] + (appliance_power_kw if t in hour_set else 0.0)
            grid = max(0.0, load - solar_kw[t])
            total += grid * tariff_inr[t]
        return round(total, 2)

    opt_cost = _calc_cost(chosen_hours)
    base_cost = _calc_cost(baseline_hours)
    avg_solar = round(sum(solar_kw[h] for h in chosen_hours) / max(len(chosen_hours), 1), 2)

    start_h = min(chosen_hours)
    end_h = (max(chosen_hours) + 1) % 24
    return {
        "chosen_hours": chosen_hours,
        "recommended_start": time(start_h, 0).strftime("%H:%M"),
        "recommended_end": time(end_h, 0).strftime("%H:%M"),
        "expected_solar_kw": avg_solar,
        "baseline_cost_inr": base_cost,
        "optimised_cost_inr": opt_cost,
        "expected_savings_inr": round(max(0.0, base_cost - opt_cost), 2),
        "rationale": f"Shifted {required_hours}h operation to hours {chosen_hours} with avg {avg_solar} kW solar availability.",
    }

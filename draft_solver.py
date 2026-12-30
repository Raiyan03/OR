from typing import Literal

from ortools.sat.python import cp_model
from pydantic import BaseModel, Field, model_validator


class Worker(BaseModel):
    id: str
    minimum: int = Field(ge=0, le=10080)
    maximum: int = Field(ge=0, le=10080)
    availability: list[list[Literal["AVAILABLE", "PREFERRED", "UNAVAILABLE"]]]
    supervisor: bool = False


class DraftRequest(BaseModel):
    employees: list[Worker] = Field(min_length=1)
    # Monday first. Absolute epoch minutes account for overnight shifts and DST.
    periods: list[list[tuple[int, int]]] = Field(min_length=7, max_length=7)
    shifts: list[tuple[int, int]] = Field(min_length=1)
    required: list[int]

    @model_validator(mode="after")
    def validate_grid(self):
        width = len(self.shifts)
        if len(self.required) != width or any(n < 1 for n in self.required):
            raise ValueError("Invalid staffing requirements")
        for row in self.periods:
            if len(row) != width or any(end <= start for start, end in row):
                raise ValueError("Invalid shift intervals")
        if len({e.id for e in self.employees}) != len(self.employees):
            raise ValueError("Duplicate employee")
        for e in self.employees:
            if len(e.availability) != 7 or any(len(row) != width for row in e.availability):
                raise ValueError("Availability must match the weekly grid")
        return self


def solve_draft(req: DraftRequest):
    model = cp_model.CpModel()
    days = range(7)
    slots = range(len(req.shifts))
    candidates = {(d, s): [] for d in days for s in slots}
    preferences, shortfalls = [], []
    for n, worker in enumerate(req.employees):
        intervals, minutes = [], []
        for d in days:
            daily = []
            for s in slots:
                pref = worker.availability[d][s]
                if pref == "UNAVAILABLE":
                    continue
                start, end = req.periods[d][s]
                x = model.NewBoolVar(f"work_{n}_{d}_{s}")
                daily.append(x)
                candidates[d, s].append((worker, x))
                intervals.append(model.NewOptionalIntervalVar(start, end-start, end, x, x.Name()))
                minutes.append((end-start) * x)
                if pref == "PREFERRED":
                    preferences.append(x * (10 if worker.supervisor else 1))
            model.AddAtMostOne(daily)
        model.AddNoOverlap(intervals)
        model.Add(sum(minutes) <= worker.maximum)
        missing = model.NewIntVar(0, worker.minimum, f"shortfall_{n}")
        model.Add(missing >= worker.minimum - sum(minutes))
        shortfalls.append(missing)

    covered = []
    for (_, s), options in candidates.items():
        model.Add(sum(x for _, x in options) <= req.required[s])
        covered.extend(x for _, x in options)

    # One extra covered position outweighs every possible secondary improvement.
    weight = 1 + sum(e.minimum for e in req.employees) + 70 * len(req.employees)
    model.Maximize(weight * sum(covered) - sum(shortfalls) + sum(preferences))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 30
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return {"status": solver.StatusName(status), "schedule": []}

    schedule = [{"day": d, "shifts": []} for d in days]
    for (d, s), options in candidates.items():
        for worker, x in options:
            if solver.Value(x):
                schedule[d]["shifts"].append({"id": worker.id, "shift": req.shifts[s]})
    return {"status": solver.StatusName(status), "schedule": schedule,
            "objective_value": solver.ObjectiveValue(),
            "statistics": {"conflicts": solver.NumConflicts(), "branches": solver.NumBranches(),
                           "wall_time": solver.WallTime()}}

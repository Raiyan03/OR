from fastapi import FastAPI
from pydantic import BaseModel
from utils import generateSchTable, getSchedule
from draft_solver import DraftRequest, solve_draft

app = FastAPI()

class Req(BaseModel):
    employees: list
    shifts: list
    hour_bank: int
    flex_hours: int

@app.get("/")
def root():
    return {"hello": "world"}

@app.post("/scheduleJason")
def schedule(req: Req):
    employees = req.employees
    shifts = req.shifts
    hour_bank = req.hour_bank
    flex_hours = req.flex_hours
    schTable = generateSchTable(employees, shifts)
    schedule = getSchedule(employees, shifts, schTable, hour_bank, flex_hours)
    return schedule

@app.post("/undistributed-schedule")
def schedule_draft(req: DraftRequest):
    """Return the best available coverage, including partially staffed days."""
    return solve_draft(req)

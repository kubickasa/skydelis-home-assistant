"""Single-home HTTPS receiver and authenticated history viewer."""
from contextlib import closing
from datetime import datetime
import os
from pathlib import Path
import secrets
import sqlite3
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Response
from fastapi.responses import FileResponse
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
KEY = os.environ["SKYDELIS_KEY"]
if len(KEY) < 32 or not KEY.isascii():
    raise ValueError("Set SKYDELIS_KEY to a long random ASCII token")
DB = os.environ.get("SKYDELIS_DB", "readings.sqlite3")


def authorize(authorization: str = Header(default="")):
    if not secrets.compare_digest(authorization.encode(), ("Bearer " + KEY).encode()):
        raise HTTPException(401)


class Session(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    id: str = Field(max_length=128)
    start: AwareDatetime
    start_known: bool
    last_seen: AwareDatetime
    duration_s: float = Field(ge=0)
    energy_wh: float = Field(ge=0)
    peak_w: float = Field(ge=0)


class Reading(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    device_id: str = Field(min_length=1, max_length=128)
    entity_id: str | None = Field(default=None, max_length=255)
    sensor_name: str | None = None
    recorded_at: AwareDatetime
    power_w: float | None
    runtime_today_min: float | None = Field(ge=0)
    event_id: str | None = Field(default=None, max_length=128)
    kind: Literal["sample", "on", "off", "observed_on", "interrupted"] = "sample"
    session: Session | None = None


def db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS readings (
            device_id TEXT, recorded_at TEXT, power_w REAL, runtime_today_min REAL,
            PRIMARY KEY(device_id, recorded_at));
        CREATE TABLE IF NOT EXISTS device_labels (
            device_id TEXT PRIMARY KEY, entity_id TEXT, sensor_name TEXT, updated REAL);
        CREATE TABLE IF NOT EXISTS events (
            device_id TEXT, event_id TEXT, kind TEXT, recorded_at TEXT,
            PRIMARY KEY(device_id,event_id));
        CREATE TABLE IF NOT EXISTS sessions (
            device_id TEXT, id TEXT, start TEXT, start_known INTEGER, last_seen TEXT,
            status TEXT, duration_s REAL, energy_wh REAL, peak_w REAL, updated REAL,
            PRIMARY KEY(device_id,id));
    """)
    return conn


@app.post("/api/device-readings", status_code=204, dependencies=[Depends(authorize)])
def receive(reading: Reading):
    device = reading.device_id
    timestamp = reading.recorded_at.isoformat()
    with closing(db()) as conn, conn:
        if reading.event_id:
            inserted = conn.execute("INSERT OR IGNORE INTO events VALUES (?,?,?,?)",
                                    (device, reading.event_id, reading.kind, timestamp))
            if not inserted.rowcount:
                return Response(status_code=204)
        conn.execute("INSERT OR IGNORE INTO readings VALUES (?,?,?,?)",
                     (device, timestamp, reading.power_w, reading.runtime_today_min))
        if reading.entity_id and reading.sensor_name:
            conn.execute("""INSERT INTO device_labels VALUES (?,?,?,?)
                ON CONFLICT(device_id) DO UPDATE SET entity_id=excluded.entity_id,
                sensor_name=excluded.sensor_name, updated=excluded.updated
                WHERE excluded.updated >= device_labels.updated""",
                (device, reading.entity_id, reading.sensor_name, reading.recorded_at.timestamp()))
        session = reading.session
        if session:
            status = reading.kind if reading.kind in {"off", "interrupted"} else "running"
            conn.execute("""INSERT INTO sessions VALUES (?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(device_id,id) DO UPDATE SET last_seen=excluded.last_seen,
                status=excluded.status, duration_s=excluded.duration_s, energy_wh=excluded.energy_wh,
                peak_w=excluded.peak_w, updated=excluded.updated
                WHERE excluded.updated > sessions.updated OR
                (excluded.updated = sessions.updated AND sessions.status='running')""",
                (device, session.id, session.start.isoformat(), session.start_known,
                 session.last_seen.isoformat(), status, session.duration_s, session.energy_wh,
                 session.peak_w, reading.recorded_at.timestamp()))
    return Response(status_code=204)


@app.get("/api/device-readings/history", dependencies=[Depends(authorize)])
def history(device_id: str):
    with closing(db()) as conn:
        sessions = conn.execute("""SELECT *, CASE WHEN duration_s>0 THEN energy_wh*3600/duration_s END AS avg_w
            FROM sessions WHERE device_id=? ORDER BY updated DESC LIMIT 100""", (device_id,)).fetchall()
        points = conn.execute("""SELECT recorded_at,power_w,runtime_today_min FROM readings
            WHERE device_id=? ORDER BY julianday(recorded_at) DESC LIMIT 1440""", (device_id,)).fetchall()
    return {"sessions": [dict(row) for row in sessions], "points": [dict(row) for row in reversed(points)]}


@app.get("/api/device-readings/devices", dependencies=[Depends(authorize)])
def devices():
    with closing(db()) as conn:
        return [r[0] for r in conn.execute("SELECT DISTINCT device_id FROM readings ORDER BY device_id")]


@app.get("/api/device-readings/device-labels", dependencies=[Depends(authorize)])
def device_labels():
    with closing(db()) as conn:
        return [dict(row) for row in conn.execute("""
            SELECT DISTINCT r.device_id, l.entity_id, l.sensor_name
            FROM readings r LEFT JOIN device_labels l ON l.device_id=r.device_id
            ORDER BY coalesce(l.sensor_name, r.device_id), r.device_id""")]


@app.get("/api/device-readings/view")
def viewer():
    return FileResponse(Path(__file__).with_name("history.html"))

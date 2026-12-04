"""Single-home receiver. Run behind the site's HTTPS reverse proxy."""
import os
import secrets
import sqlite3
from datetime import datetime

from fastapi import FastAPI, Header, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
KEY = os.environ["SKYDELIS_KEY"]
if len(KEY) < 32 or not KEY.isascii():
    raise ValueError("Set SKYDELIS_KEY to a long random ASCII token")
DB = os.environ.get("SKYDELIS_DB", "readings.sqlite3")


class Reading(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    device_id: str = Field(min_length=1, max_length=128)
    recorded_at: datetime
    power_w: float | None
    runtime_today_min: float | None = Field(ge=0)


@app.post("/api/device-readings", status_code=204)
def receive(reading: Reading, authorization: str = Header(default="")):
    if not secrets.compare_digest(authorization.encode(), ("Bearer " + KEY).encode()):
        raise HTTPException(401)
    if reading.recorded_at.utcoffset() is None:
        raise HTTPException(422, "Timestamp must include UTC offset")
    conn = sqlite3.connect(DB)
    try:
        with conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS readings (
                device_id TEXT, recorded_at TEXT, power_w REAL, runtime_today_min REAL,
                PRIMARY KEY(device_id, recorded_at))""")
            conn.execute("INSERT OR IGNORE INTO readings VALUES (?, ?, ?, ?)",
                         (reading.device_id, reading.recorded_at.isoformat(),
                          reading.power_w, reading.runtime_today_min))
    finally:
        conn.close()
    return Response(status_code=204)

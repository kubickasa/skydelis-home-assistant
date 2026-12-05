"""Aggregate piecewise-constant power observations in elapsed UTC seconds."""
from uuid import uuid4


class Meter:
    def __init__(self, threshold, saved):
        self.threshold = threshold
        self.day = saved.get("day")
        self.seconds = saved.get("seconds", 0)
        self.active = None
        self.last = None
        self.power = None
        self.previous_session = saved.get("active")

    def snapshot(self):
        return {"day": self.day, "seconds": self.seconds, "active": self.active}

    def observe(self, now, watts, heartbeat=False):
        timestamp = now.timestamp()
        if self.last is not None and timestamp < self.last:
            return []
        rows = []
        if self.previous_session:
            session = self.previous_session
            rows.append({"kind": "interrupted", "recorded_at": session["last_seen"],
                         "power_w": None, "session": session, "runtime_today_min": self.seconds / 60})
            self.previous_session = None
        midnight = now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        day = now.date().isoformat()
        if self.day != day:
            self.seconds = 0
            self.day = day
        active = self.active
        if active:
            elapsed = timestamp - self.last
            self.seconds += timestamp - max(self.last, midnight)
            active["duration_s"] += elapsed
            active["energy_wh"] += self.power * elapsed / 3600
            active["last_seen"] = now.isoformat()
        on = watts is not None and watts > self.threshold
        kind = "sample"
        if active and not on:
            kind = "interrupted" if watts is None else "off"
            self.active = None
        elif on and active is None:
            kind = "observed_on" if self.power is None else "on"
            active = self.active = {
                "id": uuid4().hex, "start": now.isoformat(), "start_known": kind == "on",
                "last_seen": now.isoformat(), "duration_s": 0.0, "energy_wh": 0.0,
                "peak_w": watts,
            }
        elif active:
            active["peak_w"] = max(active["peak_w"], watts)
        if heartbeat or kind != "sample" or (watts is None) != (self.power is None):
            rows.append({"kind": kind, "recorded_at": now.isoformat(), "power_w": watts,
                         "runtime_today_min": self.seconds / 60,
                         "session": dict(active) if active else None})
        self.last = timestamp
        self.power = watts
        return rows

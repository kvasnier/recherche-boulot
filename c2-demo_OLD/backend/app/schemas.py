from pydantic import BaseModel, Field
from typing import Optional, Literal
from uuid import UUID


Side = Literal["FRIENDLY", "HOSTILE", "UNKNOWN", "NEUTRAL"]
TaskType = Literal["OBSERVE", "GOTO", "LOITER"]
TaskStatus = Literal["PENDING", "IN_PROGRESS", "DONE", "FAILED", "CANCELLED"]


class TrackUpsert(BaseModel):
    track_id: str = Field(..., examples=["UAV-01"])
    side: Side = "FRIENDLY"
    sidc: str = "10031000001211000000"
    callsign: Optional[str] = None
    platform_type: Optional[str] = None
    status: str = "ACTIVE"

    lat: float
    lon: float
    alt_m: float = 0.0
    heading_deg: Optional[float] = None
    speed_mps: Optional[float] = None


class TrackOut(TrackUpsert):
    id: UUID


class ZoneCreate(BaseModel):
    name: str
    zone_type: str = "AOI"
    description: Optional[str] = None

    # GeoJSON polygon (simple)
    # Expect: {"type":"Polygon","coordinates":[[[lon,lat],...]]}
    polygon: dict


class ZoneOut(BaseModel):
    id: UUID
    name: str
    zone_type: str
    description: Optional[str] = None


class TaskCreate(BaseModel):
    task_type: TaskType
    track_id: str

    # For OBSERVE: provide zone_id
    zone_id: Optional[UUID] = None

    # For GOTO: provide waypoint
    target_lat: Optional[float] = None
    target_lon: Optional[float] = None
    target_alt_m: Optional[float] = None

    # Optional
    duration_s: Optional[int] = None


class TaskOut(TaskCreate):
    id: UUID
    status: TaskStatus

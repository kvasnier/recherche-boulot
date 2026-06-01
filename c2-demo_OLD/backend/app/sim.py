import asyncio
import math
import random
from dataclasses import dataclass
from typing import Optional

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from .db import AsyncSessionLocal


def _meters_to_deg_lat(m: float) -> float:
    # ~111_320 m per degree latitude
    return m / 111_320.0


def _meters_to_deg_lon(m: float, lat_deg: float) -> float:
    # degrees lon shrink by cos(lat)
    return m / (111_320.0 * max(0.1, math.cos(math.radians(lat_deg))))


@dataclass
class SimTrack:
    track_id: str
    lat: float
    lon: float
    alt_m: float
    speed_mps: float
    heading_deg: float


class Simulator:
    """
    Simple 2D kinematics simulator for demo tracks.
    Stores updates in Postgres (tracks table).
    """

    def __init__(self) -> None:
        self._task: Optional[asyncio.Task] = None
        self._running: bool = False
        self._tracks: dict[str, SimTrack] = {}
        self._dt_s: float = 1.0

    @property
    def running(self) -> bool:
        return self._running

    def status(self) -> dict:
        return {
            "running": self._running,
            "dt_s": self._dt_s,
            "num_tracks": len(self._tracks),
            "tracks": list(self._tracks.keys()),
        }

    async def spawn(
        self,
        db: AsyncSession,
        n: int = 5,
        center_lat: float = 48.8566,
        center_lon: float = 2.3522,
        radius_m: float = 1500.0,
        base_name: str = "UAV",
    ) -> dict:
        """
        Spawn n tracks around a center within radius_m.
        Also UPSERT them into DB.
        """
        for i in range(1, n + 1):
            track_id = f"{base_name}-{i:02d}"

            # random point in a disk (uniform-ish)
            r = radius_m * math.sqrt(random.random())
            ang = random.random() * 2 * math.pi
            dx = r * math.cos(ang)
            dy = r * math.sin(ang)

            lat = center_lat + _meters_to_deg_lat(dy)
            lon = center_lon + _meters_to_deg_lon(dx, center_lat)

            alt_m = random.choice([80.0, 100.0, 120.0, 150.0])
            speed_mps = random.uniform(8.0, 18.0)  # ~30–65 km/h
            heading_deg = random.uniform(0.0, 360.0)

            self._tracks[track_id] = SimTrack(
                track_id=track_id,
                lat=lat,
                lon=lon,
                alt_m=alt_m,
                speed_mps=speed_mps,
                heading_deg=heading_deg,
            )

        await self._upsert_all(db)
        return {"spawned": list(self._tracks.keys())}

    async def clear(self, db: AsyncSession) -> dict:
        """
        Clear simulator tracks from memory AND delete those tracks from DB.
        """
        ids = list(self._tracks.keys())
        self._tracks = {}

        if ids:
            q = text("DELETE FROM tracks WHERE track_id = ANY(:ids)")
            await db.execute(q, {"ids": ids})
            await db.commit()

        return {"deleted": ids}

    async def start(self, dt_s: float = 1.0) -> dict:
        if self._running:
            self._dt_s = dt_s
            return {"running": True, "dt_s": self._dt_s}

        self._running = True
        self._dt_s = dt_s
        self._task = asyncio.create_task(self._loop())
        return {"running": True, "dt_s": self._dt_s}

    async def stop(self) -> dict:
        self._running = False
        if self._task:
            self._task.cancel()
            self._task = None
        return {"running": False}

    async def _loop(self) -> None:
        try:
            while self._running:
                self._step()

                # Create a fresh DB session per tick (safe)
                async with AsyncSessionLocal() as session:
                    await self._upsert_all(session)

                await asyncio.sleep(self._dt_s)
        except asyncio.CancelledError:
            pass

    def _step(self) -> None:
        """
        Move each track forward by speed * dt in heading direction.
        Add a little random turn to keep motion interesting.
        """
        dt = self._dt_s
        for t in self._tracks.values():
            # random gentle turn
            t.heading_deg = (t.heading_deg + random.uniform(-8.0, 8.0)) % 360.0

            # distance moved in meters
            d = t.speed_mps * dt

            # heading: 0 = north, 90 = east
            heading_rad = math.radians(t.heading_deg)
            north_m = d * math.cos(heading_rad)
            east_m = d * math.sin(heading_rad)

            t.lat += _meters_to_deg_lat(north_m)
            t.lon += _meters_to_deg_lon(east_m, t.lat)

    async def _upsert_all(self, db: AsyncSession) -> None:
        """
        Write simulator state into DB using UPSERT on track_id.
        """
        if not self._tracks:
            return

        q = text("""
            INSERT INTO tracks (track_id, side, sidc, callsign, platform_type, status,
                               lat, lon, alt_m, heading_deg, speed_mps)
            VALUES (:track_id, :side, :sidc, :callsign, :platform_type, :status,
                    :lat, :lon, :alt_m, :heading_deg, :speed_mps)
            ON CONFLICT (track_id)
            DO UPDATE SET
              lat = EXCLUDED.lat,
              lon = EXCLUDED.lon,
              alt_m = EXCLUDED.alt_m,
              heading_deg = EXCLUDED.heading_deg,
              speed_mps = EXCLUDED.speed_mps,
              updated_at = NOW();
        """)

        for t in self._tracks.values():
            await db.execute(q, {
                "track_id": t.track_id,
                "side": "FRIENDLY",
                # demo SIDC; later we’ll vary by type/state
                "sidc": "10031000001211000000",
                "callsign": t.track_id,
                "platform_type": "UAV",
                "status": "ACTIVE",
                "lat": t.lat,
                "lon": t.lon,
                "alt_m": t.alt_m,
                "heading_deg": t.heading_deg,
                "speed_mps": t.speed_mps,
            })

        await db.commit()

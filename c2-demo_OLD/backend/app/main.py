import json
from fastapi import Path

from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
from uuid import UUID

from .db import get_db
from . import models, schemas

from .sim import Simulator

from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="C2 Demo Backend", version="0.1")

sim = Simulator()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
async def health(db: AsyncSession = Depends(get_db)):
    # quick DB ping
    await db.execute(text("SELECT 1"))
    return {"ok": True}


# -------------------------
# Tracks
# -------------------------
@app.get("/tracks", response_model=list[schemas.TrackOut])
async def list_tracks(db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(models.Track))
    rows = res.scalars().all()
    return [
        schemas.TrackOut(
            id=r.id,
            track_id=r.track_id,
            side=r.side,
            sidc=r.sidc,
            callsign=r.callsign,
            platform_type=r.platform_type,
            status=r.status,
            lat=r.lat,
            lon=r.lon,
            alt_m=r.alt_m,
            heading_deg=r.heading_deg,
            speed_mps=r.speed_mps,
        )
        for r in rows
    ]


@app.put("/tracks/{track_id}", response_model=schemas.TrackOut)
async def upsert_track(track_id: str, payload: schemas.TrackUpsert, db: AsyncSession = Depends(get_db)):
    # Find existing
    res = await db.execute(select(models.Track).where(models.Track.track_id == track_id))
    track = res.scalar_one_or_none()

    if track is None:
        # Insert via SQL to let DB default UUID handle? We already have DB defaults but SQLAlchemy expects id.
        # We'll insert using raw SQL to keep it beginner-simple.
        q = text("""
            INSERT INTO tracks (track_id, side, sidc, callsign, platform_type, status, lat, lon, alt_m, heading_deg, speed_mps)
            VALUES (:track_id, :side, :sidc, :callsign, :platform_type, :status, :lat, :lon, :alt_m, :heading_deg, :speed_mps)
            RETURNING id
        """)
        r = await db.execute(q, {**payload.model_dump(), "track_id": track_id})
        new_id = r.scalar_one()
        await db.commit()
        #return schemas.TrackOut(id=new_id, **payload.model_dump(), track_id=track_id)
        data = payload.model_dump()
        data["track_id"] = track_id  # force path param as source of truth
        return schemas.TrackOut(id=new_id, **data)

    # Update
    for k, v in payload.model_dump().items():
        setattr(track, k, v)
    await db.commit()
    await db.refresh(track)
    data = payload.model_dump()
    data["track_id"] = track.track_id  # or track_id (same), but keep consistent
    return schemas.TrackOut(id=track.id, **data)
    #return schemas.TrackOut(
    #    id=track.id,
    #    track_id=track.track_id,
    #    **payload.model_dump()
    #)


# -------------------------
# Zones (GeoJSON -> PostGIS)
# -------------------------
@app.post("/zones", response_model=schemas.ZoneOut)
async def create_zone(payload: schemas.ZoneCreate, db: AsyncSession = Depends(get_db)):
    # Store polygon into PostGIS geometry using ST_GeomFromGeoJSON
    q = text("""
        INSERT INTO zones (name, zone_type, description, geom)
        VALUES (:name, :zone_type, :description,
                ST_SetSRID(ST_GeomFromGeoJSON(:geojson), 4326))
        RETURNING id
    """)
    geojson_str = __import__("json").dumps(payload.polygon)
    r = await db.execute(q, {
        "name": payload.name,
        "zone_type": payload.zone_type,
        "description": payload.description,
        "geojson": geojson_str
    })
    zone_id = r.scalar_one()
    await db.commit()
    return schemas.ZoneOut(id=zone_id, name=payload.name, zone_type=payload.zone_type, description=payload.description)


@app.get("/zones", response_model=list[schemas.ZoneOut])
async def list_zones(db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(models.Zone))
    zones = res.scalars().all()
    return [schemas.ZoneOut(id=z.id, name=z.name, zone_type=z.zone_type, description=z.description) for z in zones]


# -------------------------
# Tasks
# -------------------------
@app.post("/tasks", response_model=schemas.TaskOut)
async def create_task(payload: schemas.TaskCreate, db: AsyncSession = Depends(get_db)):
    # Validate that the track exists
    res = await db.execute(select(models.Track).where(models.Track.track_id == payload.track_id))
    if res.scalar_one_or_none() is None:
        raise HTTPException(status_code=404, detail="Unknown track_id")

    # Basic validation depending on type
    if payload.task_type == "OBSERVE" and payload.zone_id is None:
        raise HTTPException(status_code=400, detail="OBSERVE requires zone_id")
    if payload.task_type == "GOTO" and (payload.target_lat is None or payload.target_lon is None):
        raise HTTPException(status_code=400, detail="GOTO requires target_lat/target_lon")

    q = text("""
        INSERT INTO tasks (task_type, status, track_id, zone_id, target_lat, target_lon, target_alt_m, duration_s)
        VALUES (:task_type, 'PENDING', :track_id, :zone_id, :target_lat, :target_lon, :target_alt_m, :duration_s)
        RETURNING id, status
    """)
    r = await db.execute(q, payload.model_dump())
    row = r.one()
    await db.commit()

    return schemas.TaskOut(id=row[0], status=row[1], **payload.model_dump())


@app.get("/tasks", response_model=list[schemas.TaskOut])
async def list_tasks(db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(models.Task))
    tasks = res.scalars().all()
    out: list[schemas.TaskOut] = []
    for t in tasks:
        out.append(schemas.TaskOut(
            id=t.id,
            task_type=t.task_type,
            status=t.status,
            track_id=t.track_id,
            zone_id=t.zone_id,
            target_lat=t.target_lat,
            target_lon=t.target_lon,
            target_alt_m=t.target_alt_m,
            duration_s=t.duration_s
        ))
    return out

@app.get("/zones/{zone_id}/geojson")
async def get_zone_geojson(
    zone_id: UUID = Path(..., description="Zone UUID"),
    db: AsyncSession = Depends(get_db),
):
    # Return the zone polygon as a GeoJSON geometry object
    q = text("""
        SELECT
          id,
          name,
          zone_type,
          description,
          ST_AsGeoJSON(geom)::json AS geom_geojson
        FROM zones
        WHERE id = :zone_id
    """)
    r = await db.execute(q, {"zone_id": zone_id})
    row = r.mappings().one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Zone not found")

    return {
        "type": "Feature",
        "geometry": row["geom_geojson"],
        "properties": {
            "id": str(row["id"]),
            "name": row["name"],
            "zone_type": row["zone_type"],
            "description": row["description"],
        },
    }


@app.get("/zones/{zone_id}/tracks", response_model=list[schemas.TrackOut])
async def get_tracks_in_zone(
    zone_id: UUID = Path(..., description="Zone UUID"),
    db: AsyncSession = Depends(get_db),
):
    # Tracks whose point intersects the zone polygon
    q = text("""
        SELECT t.*
        FROM tracks t
        JOIN zones z ON z.id = :zone_id
        WHERE ST_Intersects(z.geom, t.geom)
        ORDER BY t.updated_at DESC
    """)
    r = await db.execute(q, {"zone_id": zone_id})
    rows = r.mappings().all()

    # Convert DB rows -> TrackOut
    out = []
    for row in rows:
        out.append(
            schemas.TrackOut(
                id=row["id"],
                track_id=row["track_id"],
                side=row["side"],
                sidc=row["sidc"],
                callsign=row["callsign"],
                platform_type=row["platform_type"],
                status=row["status"],
                lat=row["lat"],
                lon=row["lon"],
                alt_m=row["alt_m"],
                heading_deg=row["heading_deg"],
                speed_mps=row["speed_mps"],
            )
        )
    return out

@app.get("/sim/status")
async def sim_status():
    return sim.status()


@app.post("/sim/spawn")
async def sim_spawn(
    n: int = 8,
    center_lat: float = 48.8566,
    center_lon: float = 2.3522,
    radius_m: float = 2000.0,
    db: AsyncSession = Depends(get_db),
):
    """
    Spawn N UAV tracks around (center_lat, center_lon) within radius_m.
    """
    return await sim.spawn(db, n=n, center_lat=center_lat, center_lon=center_lon, radius_m=radius_m)


@app.post("/sim/start")
async def sim_start(dt_s: float = 1.0):
    """
    Start the simulator update loop.
    """
    return await sim.start(dt_s=dt_s)


@app.post("/sim/stop")
async def sim_stop():
    """
    Stop the simulator update loop.
    """
    return await sim.stop()


@app.post("/sim/clear")
async def sim_clear(db: AsyncSession = Depends(get_db)):
    """
    Delete simulator tracks from DB and clear memory.
    """
    # also stop if running
    await sim.stop()
    return await sim.clear(db)



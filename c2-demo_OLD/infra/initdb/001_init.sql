-- 001_init.sql
-- PostGIS + minimal C2 schema: tracks, zones, tasks
-- Designed for "latest track state" + geo zones + tasking.

CREATE EXTENSION IF NOT EXISTS postgis;

-- Useful for UUID generation (Postgres 13+ has gen_random_uuid via pgcrypto)
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- ----------------------------------------
-- Tracks: current state of each platform (drone)
-- ----------------------------------------
CREATE TABLE IF NOT EXISTS tracks (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  track_id TEXT UNIQUE NOT NULL,              -- e.g. "UAV-01"
  side TEXT NOT NULL DEFAULT 'FRIENDLY',       -- FRIENDLY/HOSTILE/UNKNOWN/NEUTRAL
  sidc TEXT NOT NULL DEFAULT '10031000001211000000', -- demo SIDC (you will adjust)
  callsign TEXT,
  platform_type TEXT,                         -- e.g. "QUADCOPTER", "MALE_UAV"
  status TEXT NOT NULL DEFAULT 'ACTIVE',       -- ACTIVE/LOST/LANDED/etc.

  -- Position
  lat DOUBLE PRECISION NOT NULL,
  lon DOUBLE PRECISION NOT NULL,
  alt_m DOUBLE PRECISION NOT NULL DEFAULT 0,

  heading_deg DOUBLE PRECISION,
  speed_mps DOUBLE PRECISION,

  -- Geometry point in WGS84
  geom GEOMETRY(Point, 4326) GENERATED ALWAYS AS (
    ST_SetSRID(ST_MakePoint(lon, lat), 4326)
  ) STORED,

  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_tracks_geom_gist ON tracks USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_tracks_updated_at ON tracks (updated_at);

-- ----------------------------------------
-- Zones: areas of interest / observe zones / no-fly / etc.
-- ----------------------------------------
CREATE TABLE IF NOT EXISTS zones (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name TEXT NOT NULL,
  zone_type TEXT NOT NULL DEFAULT 'AOI',       -- AOI/NFZ/OBSERVE/etc.
  description TEXT,

  -- Polygon geometry in WGS84
  geom GEOMETRY(Polygon, 4326) NOT NULL,

  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_zones_geom_gist ON zones USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_zones_zone_type ON zones (zone_type);

-- ----------------------------------------
-- Tasks: tasking orders sent to platforms
-- ----------------------------------------
CREATE TABLE IF NOT EXISTS tasks (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  task_type TEXT NOT NULL,                    -- OBSERVE/GOTO/LOITER
  status TEXT NOT NULL DEFAULT 'PENDING',     -- PENDING/IN_PROGRESS/DONE/FAILED/CANCELLED

  track_id TEXT NOT NULL REFERENCES tracks(track_id) ON DELETE CASCADE,

  -- Optional target zone (for OBSERVE)
  zone_id UUID REFERENCES zones(id) ON DELETE SET NULL,

  -- Optional waypoint (for GOTO)
  target_lat DOUBLE PRECISION,
  target_lon DOUBLE PRECISION,
  target_alt_m DOUBLE PRECISION,

  -- Optional parameters
  duration_s INTEGER,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_tasks_track_id ON tasks (track_id);
CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks (status);

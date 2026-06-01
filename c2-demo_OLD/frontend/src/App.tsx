import { useEffect, useRef, useState } from "react";
import maplibregl, { Map, GeoJSONSource } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";

import type { Feature, FeatureCollection, Geometry } from "geojson";

type Track = {
  id: string;
  track_id: string;
  side: string;
  sidc: string;
  lat: number;
  lon: number;
  alt_m: number;
  heading_deg?: number | null;
  speed_mps?: number | null;
};

type Zone = {
  id: string;
  name: string;
  zone_type: string;
  description?: string | null;
};

const BACKEND = "http://localhost:8000";

export default function App() {
  const mapRef = useRef<Map | null>(null);
  const containerRef = useRef<HTMLDivElement | null>(null);

  const [tracks, setTracks] = useState<Track[]>([]);
  const [zones, setZones] = useState<Zone[]>([]);
  const [selectedZoneId, setSelectedZoneId] = useState<string>("");

  // Init map
  useEffect(() => {
    if (!containerRef.current) return;
    if (mapRef.current) return;

    const map = new maplibregl.Map({
      container: containerRef.current,
      //style: "https://demotiles.maplibre.org/style.json", // internet tiles OK for demo
      //style: "https://maplibre.github.io/demotiles/style.json",
      style: `https://api.maptiler.com/maps/streets/style.json?key=${import.meta.env.VITE_MAPTILER_KEY}`,
      center: [2.3522, 48.8566], // Paris
      zoom: 11,
    });

    map.addControl(new maplibregl.NavigationControl(), "top-right");
    mapRef.current = map;

    setTimeout(() => map.resize(), 0);

    map.on("load", () => {
      // Zones source/layer
      map.addSource("zones", {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      });

      map.addLayer({
        id: "zones-fill",
        type: "fill",
        source: "zones",
        paint: { "fill-opacity": 0.15 },
      });

      map.addLayer({
        id: "zones-line",
        type: "line",
        source: "zones",
        paint: { "line-width": 2 },
      });

      // Tracks source/layer
      map.addSource("tracks", {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      });

      map.addLayer({
        id: "tracks-circle",
        type: "circle",
        source: "tracks",
        paint: { "circle-radius": 6 },
      });

      map.addLayer({
        id: "tracks-label",
        type: "symbol",
        source: "tracks",
        layout: {
          "text-field": ["get", "track_id"],
          "text-offset": [0, 1.2],
          "text-size": 12,
        },
      });
    });

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // Poll data (simple for now; later we’ll switch to WebSocket streaming)
  useEffect(() => {
    const tick = async () => {
      const [tRes, zRes] = await Promise.all([
        fetch(`${BACKEND}/tracks`),
        fetch(`${BACKEND}/zones`),
      ]);
      const t = await tRes.json();
      const z = await zRes.json();
      setTracks(t);
      setZones(z);
      if (!selectedZoneId && z.length > 0) setSelectedZoneId(z[0].id);
    };

    tick();
    const id = window.setInterval(tick, 1000);
    return () => window.clearInterval(id);
  }, [selectedZoneId]);

  // Update map layers when tracks/zones change
  useEffect(() => {
  const map = mapRef.current;
  if (!map) return;

  const src = map.getSource("tracks") as GeoJSONSource | undefined;
  if (!src) return;

  const tracksFC: FeatureCollection = {
    type: "FeatureCollection",
    features: tracks.map(
      (tr): Feature => ({
        type: "Feature",
        geometry: { type: "Point", coordinates: [tr.lon, tr.lat] },
        properties: { track_id: tr.track_id, side: tr.side, alt_m: tr.alt_m },
      })
    ),
  };

  src.setData(tracksFC);
}, [tracks]);

  // Load selected zone geometry and display it
  useEffect(() => {
  const loadZone = async () => {
    const map = mapRef.current;
    if (!map || !selectedZoneId) return;

    const src = map.getSource("zones") as GeoJSONSource | undefined;
    if (!src) return;

    const res = await fetch(`${BACKEND}/zones/${selectedZoneId}/geojson`);
    if (!res.ok) return;

    const feature = (await res.json()) as Feature<Geometry>;

    const zonesFC: FeatureCollection = {
      type: "FeatureCollection",
      features: [feature],
    };

    src.setData(zonesFC);
  };

  loadZone();
}, [selectedZoneId]);

  // Helper: show tracks in zone (calls your new endpoint)
  /*const showTracksInZone = async () => {
    if (!selectedZoneId) return;
    const res = await fetch(`${BACKEND}/zones/${selectedZoneId}/tracks`);
    const inside = await res.json();
    alert(`Tracks in zone: ${inside.map((t: any) => t.track_id).join(", ") || "none"}`);
  };*/
  const showTracksInZone = async () => {
  if (!selectedZoneId) return;

  const res = await fetch(`${BACKEND}/zones/${selectedZoneId}/tracks`);
  if (!res.ok) {
    alert(`Error fetching tracks-in-zone: ${res.status}`);
    return;
  }

  const inside: Track[] = await res.json();
  const names = inside.map((t) => t.track_id).join(", ");

  alert(`Tracks in zone: ${names || "none"}`);
};

  return (
    <div style={{ display: "grid", gridTemplateColumns: "320px 1fr", height: "100vh" }}>
      <div style={{ padding: 12, borderRight: "1px solid #ddd" }}>
        <h3 style={{ marginTop: 0 }}>C2 Demo</h3>

        <div style={{ marginBottom: 12 }}>
          <div style={{ fontWeight: 600, marginBottom: 6 }}>Zones</div>
          <select
            style={{ width: "100%", padding: 6 }}
            value={selectedZoneId}
            onChange={(e) => setSelectedZoneId(e.target.value)}
          >
            {zones.map((z) => (
              <option key={z.id} value={z.id}>
                {z.name} ({z.zone_type})
              </option>
            ))}
          </select>
          <button style={{ width: "100%", marginTop: 8, padding: 8 }} onClick={showTracksInZone}>
            List tracks in zone
          </button>
        </div>

        <div>
          <div style={{ fontWeight: 600, marginBottom: 6 }}>Tracks</div>
          <div style={{ fontSize: 12, opacity: 0.8 }}>
            Backend: {BACKEND}
          </div>
          <ul style={{ paddingLeft: 18 }}>
            {tracks.map((t) => (
              <li key={t.id}>
                {t.track_id} — {t.lat.toFixed(4)}, {t.lon.toFixed(4)}
              </li>
            ))}
          </ul>
        </div>
      </div>

      <div ref={containerRef} style={{ width: "100%", height: "100%" }} />
    </div>
  );
}

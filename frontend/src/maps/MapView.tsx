import { CircleMarker, GeoJSON, MapContainer, Popup, TileLayer, useMapEvents } from 'react-leaflet';
import type { RiskZone, RoadReport, RouteResult, Shelter } from '../types';

interface Props { zones: RiskZone[]; shelters: Shelter[]; reports: RoadReport[]; start: [number, number] | null; route: RouteResult | null; onPick: (p: [number, number]) => void }

function Picker({ onPick }: Pick<Props, 'onPick'>) {
  useMapEvents({ click: (e) => onPick([e.latlng.lng, e.latlng.lat]) });
  return null;
}

export default function MapView({ zones, shelters, reports, start, route, onPick }: Props) {
  return (
    <MapContainer center={[28.616, 77.22]} zoom={14} className="h-full w-full">
      <TileLayer url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" attribution="&copy; OpenStreetMap contributors" />
      <Picker onPick={onPick} />
      {zones.map((z) => <GeoJSON key={z._id} data={z.geometry} interactive={false} style={{ color: z.hazard === 'flood' ? '#1667a8' : '#8a5a2b', fillOpacity: 0.3 }} />)}
      {reports.filter((r) => r.status !== 'open').map((r) => <GeoJSON key={r._id} data={r.geometry} style={{ color: r.status === 'blocked' ? '#c2322b' : '#b7791f', weight: 6 }} />)}
      {route?.baseline && <GeoJSON key={`b${route.baseline.distanceMeters}`} data={route.baseline.geometry} style={{ color: '#64748b', dashArray: '6 8' }} />}
      {route && <GeoJSON key={JSON.stringify(route.safe.geometry)} data={route.safe.geometry} style={{ color: '#0f7b5c', weight: 6 }} />}
      {shelters.map((s) => (
        <CircleMarker key={s._id} center={[s.location.coordinates[1], s.location.coordinates[0]]} radius={9} pathOptions={{ color: '#0f7b5c', fillOpacity: 0.9 }}>
          <Popup>{s.name}: {s.capacity - s.occupancy} places free</Popup>
        </CircleMarker>
      ))}
      {start && <CircleMarker center={[start[1], start[0]]} radius={8} pathOptions={{ color: '#14303d', fillOpacity: 1 }} />}
    </MapContainer>
  );
}

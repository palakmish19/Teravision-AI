import { useState } from 'react';
import { CircleMarker, MapContainer, Polyline, TileLayer, useMapEvents } from 'react-leaflet';
import { Link } from 'react-router-dom';
import { Button } from '../components/ui/button';
import { api } from '../services/api';

function Picker({ onPick }: { onPick: (p: [number, number]) => void }) {
  useMapEvents({ click: (e) => onPick([e.latlng.lat, e.latlng.lng]) });
  return null;
}

export default function ReportRoad() {
  const [points, setPoints] = useState<[number, number][]>([]); // [lat, lng] for Leaflet
  const [status, setStatus] = useState('blocked');
  const [message, setMessage] = useState('Click along the damaged road. Add a point at every bend.');

  if (!localStorage.getItem('token'))
    return <p className="p-4"><Link className="underline" to="/login">Log in</Link> to report a road.</p>;

  async function send() {
    try {
      await api('/road-reports', { status, geometry: { type: 'LineString', coordinates: points.map(([lat, lng]) => [lng, lat]) } });
      setPoints([]);
      setMessage('Report sent.');
    } catch (e) {
      setMessage((e as Error).message);
    }
  }

  return (
    <div className="flex h-full flex-col">
      <div className="flex flex-wrap items-center gap-3 p-3">
        <select className="rounded-md border bg-white p-2" aria-label="Road status" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="blocked">Blocked</option>
          <option value="restricted">Restricted</option>
        </select>
        <Button disabled={points.length < 2} onClick={send}>Send report</Button>
        <Button disabled={!points.length} onClick={() => setPoints([])}>Clear points</Button>
        <p role="status">{message}</p>
      </div>
      <div className="min-h-0 flex-1">
        <MapContainer center={[28.616, 77.22]} zoom={15} className="h-full w-full">
          <TileLayer url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" attribution="&copy; OpenStreetMap contributors" />
          <Picker onPick={(p) => setPoints((old) => [...old, p])} />
          <Polyline positions={points} pathOptions={{ color: '#c2322b', weight: 6 }} />
          {points.map((p, i) => <CircleMarker key={i} center={p} radius={5} />)}
        </MapContainer>
      </div>
    </div>
  );
}

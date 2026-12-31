import { useState } from 'react';
import { GeoJSON, MapContainer, TileLayer } from 'react-leaflet';
import { useApi } from '../hooks/useApi';
import type { RiskZone } from '../types';

const daysAgo = (n: number) => new Date(Date.now() - n * 86400000).toISOString().slice(0, 10);
const tiles = (date: string) =>
  `https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/MODIS_Terra_CorrectedReflectance_TrueColor/default/${date}/GoogleMapsCompatible_Level9/{z}/{y}/{x}.jpg`;

function Panel({ label, initial, zones }: { label: string; initial: string; zones: RiskZone[] }) {
  const [date, setDate] = useState(initial);
  return (
    <section className="flex min-h-80 flex-1 flex-col">
      <label className="p-2 font-medium">
        {label}{' '}
        <input type="date" className="rounded-md border bg-white p-1" value={date} max={daysAgo(1)}
          onChange={(e) => e.target.value && setDate(e.target.value)} />
      </label>
      <div className="min-h-0 flex-1">
        <MapContainer center={[28.6, 77.2]} zoom={7} maxZoom={11} className="h-full w-full">
          <TileLayer key={date} url={tiles(date)} maxNativeZoom={9} attribution="Imagery: NASA GIBS" />
          {zones.map((z) => <GeoJSON key={z._id} data={z.geometry} style={{ color: '#c2322b' }} />)}
        </MapContainer>
      </div>
    </section>
  );
}

export default function Satellite() {
  const zones = useApi<RiskZone>('/risk-zones');
  return (
    <div className="flex h-full flex-col">
      <p className="px-3 pt-3">Compare two days. Clouds can hide the ground.</p>
      {zones.error && <p className="px-3 text-danger">{zones.error}</p>}
      <div className="flex min-h-0 flex-1 flex-col gap-2 md:flex-row">
        <Panel label="Before" initial={daysAgo(8)} zones={zones.data} />
        <Panel label="After" initial={daysAgo(1)} zones={zones.data} />
      </div>
    </div>
  );
}

import { useState } from 'react';
import MapView from '../maps/MapView';
import { Button } from '../components/ui/button';
import { useApi } from '../hooks/useApi';
import { api } from '../services/api';
import type { RiskZone, RoadReport, RouteResult, Shelter } from '../types';

export default function MapPage() {
  const zones = useApi<RiskZone>('/risk-zones');
  const shelters = useApi<Shelter>('/shelters');
  const reports = useApi<RoadReport>('/road-reports');
  const [start, setStart] = useState<[number, number] | null>(null);
  const [route, setRoute] = useState<RouteResult | null>(null);
  const [status, setStatus] = useState('Click the map to set where you are.');
  const [busy, setBusy] = useState(false);
  const loadError = zones.error || shelters.error || reports.error;

  async function find() {
    setBusy(true);
    setStatus('Finding a route…');
    try {
      const r = await api<RouteResult>('/routes/safe', { start });
      setRoute(r);
      setStatus(`${(r.safe.distanceMeters / 1000).toFixed(1)} km to ${r.shelter?.name}. ${r.safe.crossesRisk ? 'Warning: part of this route is in a risk area.' : 'No reported risks on this route.'}`);
    } catch (e) {
      setStatus((e as Error).message);
    }
    setBusy(false);
  }

  return (
    <div className="flex h-full flex-col">
      <div className="flex flex-wrap items-center gap-3 p-3">
        <Button disabled={!start || busy} onClick={find}>Find safe route</Button>
        <p role="status">{loadError || status}</p>
      </div>
      <div className="min-h-0 flex-1">
        <MapView zones={zones.data} shelters={shelters.data} reports={reports.data} start={start} route={route}
          onPick={(p) => { if (busy) return; setStart(p); setRoute(null); setStatus('Start point set.'); }} />
      </div>
    </div>
  );
}

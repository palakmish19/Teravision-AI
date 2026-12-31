import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { useApi } from '../hooks/useApi';
import type { Alert, RiskZone } from '../types';

export default function Dashboard() {
  const alerts = useApi<Alert>('/alerts');
  const zones = useApi<RiskZone>('/risk-zones');
  const chart = ['low', 'medium', 'high', 'critical'].map((s) => ({ severity: s, zones: zones.data.filter((z) => z.severity === s).length }));
  const error = alerts.error || zones.error;

  return (
    <main className="mx-auto max-w-3xl space-y-8 p-4">
      {error && <p className="text-danger">{error}</p>}
      <section>
        <h1 className="mb-3 text-2xl font-bold">Alerts</h1>
        {alerts.data.length === 0 && <p>No alerts to show.</p>}
        {alerts.data.map((a) => (
          <article key={a._id} className="mb-2 border-l-4 border-danger bg-white p-3">
            <h2 className="font-semibold">{a.title} ({a.severity})</h2>
            <p>{a.message}</p>
          </article>
        ))}
      </section>
      <section>
        <h2 className="mb-3 text-xl font-bold">Risk zones by severity</h2>
        <ResponsiveContainer width="100%" height={240}>
          <BarChart data={chart}><XAxis dataKey="severity" /><YAxis allowDecimals={false} /><Tooltip /><Bar dataKey="zones" fill="#1667a8" /></BarChart>
        </ResponsiveContainer>
      </section>
    </main>
  );
}

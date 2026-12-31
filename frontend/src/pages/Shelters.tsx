import { FormEvent, useEffect, useState } from 'react';
import { Button } from '../components/ui/button';
import { api } from '../services/api';
import type { Shelter } from '../types';

const input = 'rounded-md border border-slate-300 bg-white p-2';

export default function Shelters() {
  const [list, setList] = useState<Shelter[]>([]);
  const [message, setMessage] = useState('');
  const load = () => api<Shelter[]>('/shelters').then(setList).catch((e: Error) => setMessage(e.message));
  useEffect(() => { load(); }, []);

  async function change(path: string, method: string, body?: unknown, done?: () => void) {
    try {
      await api(path, body, method);
      setMessage('Saved.');
      done?.();
      await load();
    } catch (e) {
      setMessage((e as Error).message);
    }
  }

  function add(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const f = new FormData(form);
    change('/shelters', 'POST', {
      name: f.get('name'),
      capacity: Number(f.get('capacity')),
      location: { type: 'Point', coordinates: [Number(f.get('lng')), Number(f.get('lat'))] },
    }, () => form.reset());
  }

  return (
    <main className="mx-auto max-w-3xl space-y-4 p-4">
      <h1 className="text-2xl font-bold">Shelters</h1>
      <p>Only admins can make changes.</p>
      <form onSubmit={add} className="flex flex-wrap gap-2">
        <input className={input} name="name" placeholder="Name" aria-label="Name" required />
        <input className={input} name="lat" type="number" step="any" min={-90} max={90} placeholder="Latitude" aria-label="Latitude" required />
        <input className={input} name="lng" type="number" step="any" min={-180} max={180} placeholder="Longitude" aria-label="Longitude" required />
        <input className={input} name="capacity" type="number" min={0} placeholder="Capacity" aria-label="Capacity" required />
        <Button type="submit">Add shelter</Button>
      </form>
      <p role="status">{message}</p>
      {list.map((s) => (
        <div key={s._id} className="flex flex-wrap items-center gap-3 border-b py-2">
          <strong className="flex-1">{s.name}</strong>
          <label>
            People inside{' '}
            <input className={`${input} w-24`} type="number" min={0} max={s.capacity} defaultValue={s.occupancy}
              onBlur={(e) => {
                const value = Number(e.target.value);
                if (value !== s.occupancy) change(`/shelters/${s._id}`, 'PATCH', { occupancy: value });
              }} />{' '}
            of {s.capacity}
          </label>
          <Button onClick={() => window.confirm(`Delete ${s.name}?`) && change(`/shelters/${s._id}`, 'DELETE')}>Delete</Button>
        </div>
      ))}
    </main>
  );
}

import { FormEvent, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button } from '../components/ui/button';
import { api } from '../services/api';

const input = 'w-full rounded-md border border-slate-300 bg-white p-2';

export default function Login() {
  const [isNew, setIsNew] = useState(false);
  const [error, setError] = useState('');
  const navigate = useNavigate();

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError('');
    const fields = Object.fromEntries(new FormData(e.currentTarget));
    try {
      const { token } = await api<{ token: string }>(isNew ? '/auth/register' : '/auth/login', fields);
      localStorage.setItem('token', token);
      navigate('/report');
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <main className="mx-auto max-w-sm space-y-3 p-4">
      <h1 className="text-2xl font-bold">{isNew ? 'Create account' : 'Log in'}</h1>
      <form onSubmit={submit} className="space-y-3">
        {isNew && <input className={input} name="name" placeholder="Name" aria-label="Name" required />}
        <input className={input} name="email" type="email" placeholder="Email" aria-label="Email" required />
        <input className={input} name="password" type="password" placeholder="Password (8+ characters)" aria-label="Password" minLength={8} required />
        <Button type="submit">{isNew ? 'Create account' : 'Log in'}</Button>
      </form>
      {error && <p role="alert" className="text-danger">{error}</p>}
      <button className="underline" onClick={() => setIsNew(!isNew)}>{isNew ? 'I already have an account' : 'Create a new account'}</button>
    </main>
  );
}

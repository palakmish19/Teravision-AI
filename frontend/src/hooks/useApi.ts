import { useEffect, useState } from 'react';
import { api } from '../services/api';

export function useApi<T>(path: string) {
  const [data, setData] = useState<T[]>([]);
  const [error, setError] = useState('');
  useEffect(() => {
    api<T[]>(path).then(setData).catch((e: Error) => setError(e.message));
  }, [path]);
  return { data, error };
}

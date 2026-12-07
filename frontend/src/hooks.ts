/**
 * Data hooks: usePoll(fn, ms) re-fetches on an interval while mounted (task monitor/detail refresh every 1.5s).
 */
import { useCallback, useEffect, useState } from 'react';

export function usePoll<T>(fn: () => Promise<T>, ms: number, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(() => fn().then(d => { setData(d); setError(null); }).catch(e => setError(String(e.message ?? e))), deps);
  useEffect(() => {
    load();
    if (!ms) return;
    const t = setInterval(load, ms);
    return () => clearInterval(t);
  }, [load, ms]);
  return { data, error, reload: load };
}

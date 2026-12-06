import { useCallback, useEffect, useRef, useState } from "react";
import { apiGet } from "../services/api";

/** Fetch GET `path` on mount, exposing data, error, loading and reload(). */
export function useApi(path) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  // Only the newest request may write state, so a slow earlier response cannot
  // overwrite a newer one (e.g. typing in the flight search).
  const requestId = useRef(0);

  const load = useCallback(async () => {
    const id = requestId.current + 1;
    requestId.current = id;
    setLoading(true);
    setError(null);
    try {
      const payload = await apiGet(path);
      if (id !== requestId.current) return;
      setData(payload.data);
    } catch (err) {
      if (id !== requestId.current) return;
      setError(err);
      setData(null);
    } finally {
      if (id === requestId.current) setLoading(false);
    }
  }, [path]);

  useEffect(() => {
    load();
  }, [load]);

  return { data, error, loading, reload: load };
}

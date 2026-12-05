import { useCallback, useEffect, useState } from "react";
import { api } from "../services/api.js";

export function useApi(path, interval = 2000) {
  const [state, setState] = useState({ data: null, error: null });
  const load = useCallback(async () => {
    try {
      setState({ data: await api(path), error: null });
    } catch (e) {
      setState((s) => ({ data: s.data, error: e.message }));
    }
  }, [path]);
  useEffect(() => {
    let alive = true, timer;
    const loop = async () => {
      await load();
      if (alive && interval) timer = setTimeout(loop, interval);
    };
    loop();
    return () => { alive = false; clearTimeout(timer); };
  }, [load, interval]);
  return { ...state, reload: load };
}

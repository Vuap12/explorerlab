import { useEffect, useState } from "react";
import { ApiError, api } from "./api";

type State<T> = { data: T | null; error: string | null; loading: boolean };

/** Fetch one JSON route, aborting the previous request when the path changes. */
export function useResource<T>(path: string | null): State<T> & { reload: () => void } {
  const [state, setState] = useState<State<T>>({ data: null, error: null, loading: path !== null });
  const [tick, setTick] = useState(0);

  useEffect(() => {
    if (!path) {
      setState({ data: null, error: null, loading: false });
      return;
    }
    const controller = new AbortController();
    setState((previous) => ({ ...previous, loading: true, error: null }));
    api<T>(path)
      .then((data) => {
        if (!controller.signal.aborted) setState({ data, error: null, loading: false });
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        const message =
          error instanceof ApiError ? error.message : error instanceof Error ? error.message : String(error);
        setState({ data: null, error: message, loading: false });
      });
    return () => controller.abort();
  }, [path, tick]);

  return { ...state, reload: () => setTick((value) => value + 1) };
}

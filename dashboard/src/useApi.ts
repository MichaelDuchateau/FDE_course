import { useCallback, useEffect, useState } from "react";
import { get } from "./api";

const REFRESH_MS = 2000;

interface Loaded<T> {
  data: T | undefined;
  failed: boolean;
  refresh: () => Promise<void>;
}

/** Reads a path of the API and keeps it up to date. */
export function useApi<T>(path: string): Loaded<T> {
  const [data, setData] = useState<T>();
  const [failed, setFailed] = useState(false);

  const refresh = useCallback(
    () =>
      get<T>(path).then(
        (result) => {
          setData(result);
          setFailed(false);
        },
        () => {
          setFailed(true);
        },
      ),
    [path],
  );

  useEffect(() => {
    void refresh();
    const timer = setInterval(() => void refresh(), REFRESH_MS);
    return () => {
      clearInterval(timer);
    };
  }, [refresh]);

  return { data, failed, refresh };
}

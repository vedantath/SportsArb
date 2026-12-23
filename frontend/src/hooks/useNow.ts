import { useEffect, useState } from "react";

/** Current time in ms, refreshed on an interval. Keeps render pure (no Date.now() in render). */
export function useNow(intervalMs = 1000): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), intervalMs);
    return () => clearInterval(id);
  }, [intervalMs]);
  return now;
}

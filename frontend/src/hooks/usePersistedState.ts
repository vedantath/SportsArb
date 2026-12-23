import { useCallback, useSyncExternalStore } from "react";

/**
 * useState-like hook backed by localStorage. Renders `initial` on the server and
 * first client pass (no hydration mismatch), then switches to the stored value.
 */
export function usePersistedState<T>(key: string, initial: T): [T, (v: T) => void] {
  const subscribe = useCallback(
    (cb: () => void) => {
      const onStorage = (e: StorageEvent) => {
        if (e.key === key || e.key === null) cb();
      };
      window.addEventListener("storage", onStorage);
      window.addEventListener(`persisted:${key}`, cb);
      return () => {
        window.removeEventListener("storage", onStorage);
        window.removeEventListener(`persisted:${key}`, cb);
      };
    },
    [key],
  );

  // Snapshot is the raw string so it stays referentially stable between reads.
  const raw = useSyncExternalStore(
    subscribe,
    () => window.localStorage.getItem(key),
    () => null,
  );

  let value = initial;
  if (raw !== null) {
    try {
      value = JSON.parse(raw) as T;
    } catch {
      value = initial;
    }
  }

  const set = useCallback(
    (v: T) => {
      window.localStorage.setItem(key, JSON.stringify(v));
      window.dispatchEvent(new Event(`persisted:${key}`));
    },
    [key],
  );

  return [value, set];
}

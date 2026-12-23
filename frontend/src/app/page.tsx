"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import type { Opportunity, Source, Sport } from "@/types/arbitrage";
import { fetchOpportunities, fetchMeta, withFreshness, DEFAULT_FRESH_SECONDS } from "@/lib/api";
import { useNow } from "@/hooks/useNow";
import { mockOpportunities } from "@/data/mockOpportunities";
import { Header } from "@/components/Header";
import { StatsBar } from "@/components/StatsBar";
import { FilterBar } from "@/components/FilterBar";
import { OpportunityCard } from "@/components/OpportunityCard";
import { StakeCalculator } from "@/components/StakeCalculator";
import { EmptyState } from "@/components/EmptyState";
import { SourceToggle } from "@/components/SourceToggle";
import { DemoBanner } from "@/components/DemoBanner";
import { usePersistedState } from "@/hooks/usePersistedState";

const REFRESH_MS = 30_000;

const isFiniteNumber = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v) && v >= 0;

export default function Page() {
  const [opportunities, setOpportunities] = useState<Opportunity[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [freshSeconds, setFreshSeconds] = useState(DEFAULT_FRESH_SECONDS);
  const [demoAvailable, setDemoAvailable] = useState(false);
  // null until /meta tells us whether the demo feed exists, so we never flash the wrong source
  const [source, setSource] = useState<Source | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [sport, setSport] = useState<Sport | "all">("all");
  const [minRoi, setMinRoi] = usePersistedState<number>("sportsarb:minRoi", 0, isFiniteNumber);

  const load = useCallback(async (signal?: AbortSignal) => {
    if (!source) return;
    // Preview the UI with sample data: http://localhost:3000/?demo=1 (dev only)
    if (process.env.NODE_ENV !== "production" && new URLSearchParams(window.location.search).has("demo")) {
      setOpportunities(mockOpportunities);
      setError(null);
      setLoading(false);
      return;
    }
    try {
      const [data, meta] = await Promise.all([
        fetchOpportunities(source, signal),
        fetchMeta(signal).catch(() => null), // older backend without /meta: keep the default window
      ]);
      if (meta) {
        setFreshSeconds(meta.freshWindowSeconds);
        setDemoAvailable(meta.demoAvailable);
      }
      setOpportunities(data);
      setError(null);
    } catch (e) {
      if ((e as Error).name === "AbortError") return;
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, [source]);

  // Pick the starting source once: Demo when the backend offers it (so a visitor never lands on an empty page).
  useEffect(() => {
    const controller = new AbortController();
    fetchMeta(controller.signal)
      .then((m) => {
        setFreshSeconds(m.freshWindowSeconds);
        setDemoAvailable(m.demoAvailable);
        setSource(m.demoAvailable ? "demo" : "live");
      })
      .catch((e) => {
        if ((e as Error).name !== "AbortError") setSource("live"); // older backend / API down: live view reports the error
      });
    return () => controller.abort();
  }, []);

  const changeSource = useCallback((next: Source) => {
    setSource(next);
    setOpportunities([]); // don't show the other feed's cards while the new one loads
    setLoading(true);
    setSelectedId(null);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    load(controller.signal);
    const id = setInterval(() => load(controller.signal), REFRESH_MS);
    return () => {
      controller.abort();
      clearInterval(id);
    };
  }, [load]);

  const now = useNow(10_000);
  const live = useMemo(
    () => opportunities.map((o) => withFreshness(o, freshSeconds, now)),
    [opportunities, freshSeconds, now],
  );

  const filtered = useMemo(
    () => live.filter((o) => (sport === "all" || o.sport === sport) && o.roi >= minRoi),
    [live, sport, minRoi],
  );

  // Look the selection up by id so it follows refreshes (and clears if the arb disappears).
  const selected = selectedId ? live.find((o) => o.id === selectedId) ?? null : null;

  return (
    <div className="min-h-screen">
      <Header opportunityCount={opportunities.length} />
      <main className="container mx-auto px-4 py-6">
        {selected ? (
          <StakeCalculator opportunity={selected} onBack={() => setSelectedId(null)} />
        ) : (
          <>
            {demoAvailable && source && (
              <div className="flex justify-end mb-4">
                <SourceToggle source={source} onChange={changeSource} />
              </div>
            )}
            {source === "demo" && <DemoBanner />}
            <StatsBar opportunities={filtered} />
            <FilterBar
              selectedSport={sport}
              onSportChange={setSport}
              minRoi={minRoi}
              onMinRoiChange={setMinRoi}
              maxRoi={Math.max(5, Math.ceil(Math.max(0, ...live.map((o) => o.roi))), Math.ceil(minRoi))}
            />
            {error && (
              <div className="glass-card rounded-xl p-4 mb-6 text-sm text-[hsl(var(--warning))]">
                Couldn&apos;t reach the API ({error}). Retrying every 30s.
              </div>
            )}
            {loading ? (
              <p className="text-center text-muted-foreground py-16">Loading opportunities…</p>
            ) : filtered.length === 0 && !error ? (
              <EmptyState
                source={source ?? "live"}
                onSwitchToDemo={demoAvailable && source === "live" ? () => changeSource("demo") : undefined}
              />
            ) : (
              <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                {filtered.map((o) => (
                  <OpportunityCard key={o.id} opportunity={o} onSelect={(x) => setSelectedId(x.id)} />
                ))}
              </div>
            )}
          </>
        )}
      </main>
    </div>
  );
}

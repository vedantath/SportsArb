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
import { LiveStatus } from "@/components/LiveStatus";
import { Footer } from "@/components/Footer";
import { usePersistedState } from "@/hooks/usePersistedState";

const REFRESH_MS = 30_000;

const isFiniteNumber = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v) && v >= 0;

export default function Page() {
  const [opportunities, setOpportunities] = useState<Opportunity[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [freshSeconds, setFreshSeconds] = useState(DEFAULT_FRESH_SECONDS);
  const [liveStatus, setLiveStatus] = useState<{ paused: boolean; lastUpdated: Date | null }>({ paused: false, lastUpdated: null });
  // null until the URL is read on mount, so a shared ?source=demo link never flashes the Live view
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
        setLiveStatus(meta.live);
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

  // Live is the default; the Demo option is opt-in, and a ?source=demo link opens it directly.
  useEffect(() => {
    setSource(new URLSearchParams(window.location.search).get("source") === "demo" ? "demo" : "live");
  }, []);

  const changeSource = useCallback((next: Source) => {
    setSource(next);
    setOpportunities([]); // don't show the other feed's cards while the new one loads
    setLoading(true);
    setSelectedId(null);
    const url = new URL(window.location.href);
    if (next === "demo") url.searchParams.set("source", "demo");
    else url.searchParams.delete("source");
    window.history.replaceState(null, "", url);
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
            {source && (
              <div className="flex justify-end mb-4">
                <SourceToggle source={source} onChange={changeSource} />
              </div>
            )}
            {source === "demo" && <DemoBanner />}
            {source === "live" && <LiveStatus paused={liveStatus.paused} lastUpdated={liveStatus.lastUpdated} now={now} />}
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
                onSwitchToDemo={source === "live" ? () => changeSource("demo") : undefined}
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
      <Footer />
    </div>
  );
}

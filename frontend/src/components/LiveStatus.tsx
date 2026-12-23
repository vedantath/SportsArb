import { PauseCircle, RefreshCw } from "lucide-react";
import { formatAgo } from "@/lib/arbitrage";

interface LiveStatusProps {
  paused: boolean;
  lastUpdated: Date | null;
  now: number;
}

/** Tells the visitor how current the real-odds feed is, or that it is paused to conserve quota. */
export function LiveStatus({ paused, lastUpdated, now }: LiveStatusProps) {
  if (paused) {
    return (
      <div role="status" className="glass-card rounded-xl p-4 mb-6 flex items-start gap-3 border border-warning/30 bg-warning/5 text-sm">
        <PauseCircle className="w-5 h-5 text-warning shrink-0 mt-0.5" />
        <p className="text-muted-foreground">
          <span className="font-semibold text-warning">Live feed paused.</span> The odds provider&apos;s request
          quota is nearly used up, so real-odds polling is on hold until it resets.
          {lastUpdated && <> Last updated {formatAgo(now - lastUpdated.getTime())}.</>} The Demo feed is unaffected.
        </p>
      </div>
    );
  }
  return (
    <p className="flex items-center gap-1.5 text-xs text-muted-foreground mb-4">
      <RefreshCw className="w-3.5 h-3.5" />
      {lastUpdated ? `Real odds updated ${formatAgo(now - lastUpdated.getTime())}` : "Waiting for the first real-odds update"}
    </p>
  );
}

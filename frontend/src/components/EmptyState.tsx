import { SearchX } from 'lucide-react';
import type { Source } from '@/types/arbitrage';

interface EmptyStateProps {
  source?: Source;
  /** When provided on the live view, offers a way to the demo feed. */
  onSwitchToDemo?: () => void;
}

export function EmptyState({ source = 'live', onSwitchToDemo }: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center justify-center py-16 text-center">
      <div className="w-16 h-16 rounded-2xl bg-secondary flex items-center justify-center mb-4">
        <SearchX className="w-8 h-8 text-muted-foreground" />
      </div>
      <h3 className="text-lg font-semibold text-foreground mb-2">
        No opportunities found
      </h3>
      {source === 'live' ? (
        <>
          <p className="text-muted-foreground max-w-md">
            No real arbitrage exists right now, which is normal: sportsbooks price tightly and real arbs are
            rare and short-lived. Try lowering the minimum ROI, or check back soon.
          </p>
          {onSwitchToDemo && (
            <button
              type="button"
              onClick={onSwitchToDemo}
              className="mt-4 px-4 py-2 rounded-lg text-sm font-semibold border border-warning/30 bg-warning/10 text-warning hover:bg-warning/20 transition-colors"
            >
              View the demo feed
            </button>
          )}
        </>
      ) : (
        <p className="text-muted-foreground max-w-sm">
          Try lowering the minimum ROI or choosing a different sport.
        </p>
      )}
    </div>
  );
}

import { SearchX } from 'lucide-react';

export function EmptyState() {
  return (
    <div className="flex flex-col items-center justify-center py-16 text-center">
      <div className="w-16 h-16 rounded-2xl bg-secondary flex items-center justify-center mb-4">
        <SearchX className="w-8 h-8 text-muted-foreground" />
      </div>
      <h3 className="text-lg font-semibold text-foreground mb-2">
        No opportunities found
      </h3>
      <p className="text-muted-foreground max-w-sm">
        Try adjusting your filters or check back soon. Arbitrage opportunities appear and disappear quickly.
      </p>
    </div>
  );
}

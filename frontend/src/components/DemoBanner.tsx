import { FlaskConical } from "lucide-react";

export function DemoBanner() {
  return (
    <div
      role="note"
      className="glass-card rounded-xl p-4 mb-6 flex items-start gap-3 border border-warning/30 bg-warning/5 text-sm"
    >
      <FlaskConical className="w-5 h-5 text-warning shrink-0 mt-0.5" />
      <p className="text-muted-foreground">
        <span className="font-semibold text-warning">Simulated data.</span> These fixtures and prices are
        generated for demonstration. They are not real games or real sportsbook odds, and they are not betting
        advice. Switch to <span className="font-semibold text-foreground">Live</span> to see real odds.
      </p>
    </div>
  );
}

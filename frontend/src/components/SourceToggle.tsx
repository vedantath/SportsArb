import type { Source } from "@/types/arbitrage";
import { cn } from "@/lib/utils";

interface SourceToggleProps {
  source: Source;
  onChange: (source: Source) => void;
}

const options: { value: Source; label: string; hint: string }[] = [
  { value: "live", label: "Live", hint: "Real odds from sportsbooks (arbs are rare)" },
  { value: "demo", label: "Demo", hint: "Simulated fixtures that always have arbs" },
];

export function SourceToggle({ source, onChange }: SourceToggleProps) {
  return (
    <div role="group" aria-label="Data source" className="inline-flex rounded-lg border border-border bg-secondary/50 p-1">
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          title={o.hint}
          aria-pressed={source === o.value}
          onClick={() => onChange(o.value)}
          className={cn(
            "px-4 py-1.5 rounded-md text-sm font-semibold transition-all",
            source === o.value
              ? o.value === "demo"
                ? "bg-warning/20 text-warning"
                : "bg-primary/20 text-primary"
              : "text-muted-foreground hover:text-foreground",
          )}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

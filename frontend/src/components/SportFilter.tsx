import { Sport } from '@/types/arbitrage';
import { cn } from '@/lib/utils';
import { sportLabels, sportColors } from '@/lib/sports';

interface SportFilterProps {
  selectedSport: Sport | 'all';
  onSelect: (sport: Sport | 'all') => void;
}

const sports: { value: Sport | 'all'; label: string; color: string }[] = [
  { value: 'all', label: 'All Sports', color: 'bg-primary/20 text-primary border-primary/30' },
  ...(Object.keys(sportLabels) as Sport[]).map((s) => ({
    value: s,
    label: sportLabels[s],
    color: sportColors[s],
  })),
];

export function SportFilter({ selectedSport, onSelect }: SportFilterProps) {
  return (
    <div className="flex gap-2 flex-wrap">
      {sports.map((sport) => (
        <button
          key={sport.value}
          onClick={() => onSelect(sport.value)}
          className={cn(
            'px-4 py-2 rounded-lg text-sm font-semibold border transition-all',
            selectedSport === sport.value
              ? sport.color
              : 'bg-secondary/50 text-muted-foreground border-border hover:bg-secondary'
          )}
        >
          {sport.label}
        </button>
      ))}
    </div>
  );
}

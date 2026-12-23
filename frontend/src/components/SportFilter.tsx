import { Sport } from '@/types/arbitrage';
import { cn } from '@/lib/utils';

interface SportFilterProps {
  selectedSport: Sport | 'all';
  onSelect: (sport: Sport | 'all') => void;
}

const sports: { value: Sport | 'all'; label: string; color: string }[] = [
  { value: 'all', label: 'All Sports', color: 'bg-primary/20 text-primary border-primary/30' },
  { value: 'nba', label: 'NBA', color: 'bg-orange-500/20 text-orange-400 border-orange-500/30' },
  { value: 'nfl', label: 'NFL', color: 'bg-blue-500/20 text-blue-400 border-blue-500/30' },
  { value: 'ncaaf', label: 'NCAAF', color: 'bg-red-500/20 text-red-400 border-red-500/30' },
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

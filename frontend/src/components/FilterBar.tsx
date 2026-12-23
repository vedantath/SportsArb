import { Sport } from '@/types/arbitrage';
import { SportFilter } from './SportFilter';
import { Slider } from '@/components/ui/slider';
import { Label } from '@/components/ui/label';

interface FilterBarProps {
  selectedSport: Sport | 'all';
  onSportChange: (sport: Sport | 'all') => void;
  minRoi: number;
  onMinRoiChange: (roi: number) => void;
  maxRoi?: number;
}

export function FilterBar({ 
  selectedSport, 
  onSportChange, 
  minRoi, 
  onMinRoiChange,
  maxRoi = 5,
}: FilterBarProps) {
  return (
    <div className="glass-card rounded-xl p-4 mb-6">
      <div className="flex flex-col md:flex-row md:items-center gap-4 md:gap-8">
        <div className="flex-1">
          <Label className="text-sm text-muted-foreground mb-2 block">Filter by Sport</Label>
          <SportFilter selectedSport={selectedSport} onSelect={onSportChange} />
        </div>
        
        <div className="w-full md:w-64">
          <Label className="text-sm text-muted-foreground mb-2 block">
            Min ROI: <span className="font-mono text-profit">{minRoi.toFixed(1)}%</span>
          </Label>
          <Slider
            value={[minRoi]}
            onValueChange={([val]) => onMinRoiChange(val)}
            min={0}
            max={maxRoi}
            step={0.1}
            className="py-2"
          />
        </div>
      </div>
    </div>
  );
}

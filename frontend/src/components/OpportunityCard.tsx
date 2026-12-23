'use client';

import { Opportunity } from '@/types/arbitrage';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { formatAmericanOdds, getTimeUntil, getRoiTier } from '@/lib/arbitrage';
import { sportLabels, sportColors } from '@/lib/sports';
import { useNow } from '@/hooks/useNow';
import { Clock, TrendingUp, Zap } from 'lucide-react';
import { cn } from '@/lib/utils';

interface OpportunityCardProps {
  opportunity: Opportunity;
  onSelect: (opportunity: Opportunity) => void;
}

export function OpportunityCard({ opportunity, onSelect }: OpportunityCardProps) {
  const now = useNow();
  const roiTier = getRoiTier(opportunity.roi);
  const timeUntil = getTimeUntil(opportunity.commenceTime, now);
  const timeSinceUpdate = Math.max(0, Math.floor((now - opportunity.updatedAt.getTime()) / 1000));

  return (
    <div 
      className={cn(
        "glass-card rounded-xl p-5 transition-all hover:border-profit/30 cursor-pointer group",
        opportunity.isFresh && "glow-profit"
      )}
      onClick={() => onSelect(opportunity)}
    >
      {/* Header */}
      <div className="flex items-start justify-between mb-4">
        <div className="flex items-center gap-2">
          <Badge className={sportColors[opportunity.sport]}>
            {sportLabels[opportunity.sport]}
          </Badge>
          {opportunity.isFresh ? (
            <Badge variant="fresh" className="gap-1">
              <Zap className="w-3 h-3" />
              Fresh
            </Badge>
          ) : (
            <Badge variant="stale">{timeSinceUpdate}s ago</Badge>
          )}
        </div>
        <div className="flex items-center gap-1 text-muted-foreground text-sm">
          <Clock className="w-4 h-4" />
          {timeUntil}
        </div>
      </div>

      {/* Matchup */}
      <div className="mb-4">
        <h3 className="font-semibold text-foreground text-lg leading-tight">
          {opportunity.awayTeam}
        </h3>
        <p className="text-muted-foreground text-sm">@ {opportunity.homeTeam}</p>
      </div>

      {/* Legs */}
      <div className="space-y-2 mb-4">
        {opportunity.legs.map((leg, idx) => (
          <div 
            key={idx}
            className="flex items-center justify-between bg-secondary/50 rounded-lg px-3 py-2"
          >
            <div className="flex flex-col">
              <span className="text-sm font-medium text-foreground">{leg.label}</span>
              <span className="text-xs text-muted-foreground">{leg.bookName}</span>
            </div>
            <span className="font-mono font-bold text-foreground">
              {formatAmericanOdds(leg.odds)}
            </span>
          </div>
        ))}
      </div>

      {/* ROI */}
      <div className="flex items-center justify-between pt-3 border-t border-border/50">
        <div className="flex items-center gap-2">
          <TrendingUp className={cn(
            "w-5 h-5",
            roiTier === 'high' && "text-profit",
            roiTier === 'medium' && "text-warning",
            roiTier === 'low' && "text-muted-foreground"
          )} />
          <span className="text-sm text-muted-foreground">Est. ROI</span>
        </div>
        <Badge 
          variant="profit" 
          className={cn(
            "text-base px-3 py-1",
            roiTier === 'high' && "bg-profit/20",
            roiTier === 'medium' && "bg-warning/20 text-warning border-warning/30",
            roiTier === 'low' && "bg-muted text-muted-foreground border-muted-foreground/30"
          )}
        >
          +{opportunity.roi.toFixed(2)}%
        </Badge>
      </div>

      {/* CTA */}
      <Button 
        variant="profit" 
        className="w-full mt-4 opacity-0 group-hover:opacity-100 transition-opacity"
      >
        Calculate Stakes
      </Button>
    </div>
  );
}

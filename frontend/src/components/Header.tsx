import { Badge } from '@/components/ui/badge';
import { TrendingUp, Zap } from 'lucide-react';

interface HeaderProps {
  opportunityCount: number;
}

export function Header({ opportunityCount }: HeaderProps) {
  return (
    <header className="border-b border-border/50 bg-card/50 backdrop-blur-xl sticky top-0 z-50">
      <div className="container mx-auto px-4 py-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-profit to-accent flex items-center justify-center">
              <TrendingUp className="w-6 h-6 text-primary-foreground" />
            </div>
            <div>
              <h1 className="font-bold text-xl text-foreground tracking-tight">
                SportsArb
              </h1>
              <p className="text-xs text-muted-foreground">Sports Arbitrage Scanner</p>
            </div>
          </div>
          
          <div className="flex items-center gap-4">
            <Badge variant="fresh" className="gap-1.5 py-1.5 px-3">
              <Zap className="w-3.5 h-3.5" />
              {opportunityCount} {opportunityCount === 1 ? "Opportunity" : "Opportunities"}
            </Badge>
          </div>
        </div>
      </div>
    </header>
  );
}

import { Opportunity } from '@/types/arbitrage';
import { TrendingUp, Clock, Activity } from 'lucide-react';

interface StatsBarProps {
  opportunities: Opportunity[];
}

export function StatsBar({ opportunities }: StatsBarProps) {
  const avgRoi = opportunities.length > 0
    ? opportunities.reduce((sum, o) => sum + o.roi, 0) / opportunities.length
    : 0;
  
  const freshCount = opportunities.filter(o => o.isFresh).length;

  const stats = [
    {
      icon: Activity,
      label: 'Active Arbs',
      value: opportunities.length,
      color: 'text-info',
    },
    {
      icon: TrendingUp,
      label: 'Avg ROI',
      value: `${avgRoi.toFixed(2)}%`,
      color: 'text-profit',
    },
    {
      icon: Clock,
      label: 'Fresh',
      value: freshCount,
      color: 'text-warning',
    },
  ];

  return (
    <div className="grid grid-cols-3 gap-4 mb-6">
      {stats.map((stat, idx) => (
        <div 
          key={idx}
          className="glass-card rounded-xl p-4 text-center"
        >
          <stat.icon className={`w-5 h-5 mx-auto mb-2 ${stat.color}`} />
          <div className="font-mono font-bold text-xl text-foreground">
            {stat.value}
          </div>
          <div className="text-xs text-muted-foreground">{stat.label}</div>
        </div>
      ))}
    </div>
  );
}

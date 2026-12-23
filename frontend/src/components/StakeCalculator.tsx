'use client';

import { useState, useMemo } from 'react';
import { Opportunity, StakeCalculation } from '@/types/arbitrage';
import { calculateStakes, formatAmericanOdds } from '@/lib/arbitrage';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { sportLabels, sportColors } from '@/lib/sports';
import { ArrowLeft, Calculator, DollarSign, TrendingUp } from 'lucide-react';

interface StakeCalculatorProps {
  opportunity: Opportunity;
  onBack: () => void;
}

export function StakeCalculator({ opportunity, onBack }: StakeCalculatorProps) {
  const [bankroll, setBankroll] = useState<string>('100');
  
  const calculation = useMemo<StakeCalculation | null>(() => {
    const amount = parseFloat(bankroll);
    if (isNaN(amount) || amount <= 0) return null;
    return calculateStakes(opportunity, amount);
  }, [bankroll, opportunity]);

  return (
    <div className="glass-card rounded-2xl p-6 max-w-lg mx-auto animate-fade-in">
      {/* Header */}
      <div className="flex items-center gap-3 mb-6">
        <Button variant="ghost" size="icon" onClick={onBack}>
          <ArrowLeft className="w-5 h-5" />
        </Button>
        <div className="flex-1">
          <div className="flex items-center gap-2 mb-1">
            <Badge className={sportColors[opportunity.sport]}>
              {sportLabels[opportunity.sport]}
            </Badge>
          </div>
          <h2 className="font-bold text-xl text-foreground">
            {opportunity.awayTeam} @ {opportunity.homeTeam}
          </h2>
        </div>
      </div>

      {/* Bankroll Input */}
      <div className="mb-6">
        <label className="block text-sm font-medium text-muted-foreground mb-2">
          Total Bankroll
        </label>
        <div className="relative">
          <DollarSign className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-muted-foreground" />
          <Input
            type="number"
            value={bankroll}
            onChange={(e) => setBankroll(e.target.value)}
            className="pl-10 text-lg font-mono h-12 bg-secondary border-border"
            placeholder="Enter amount"
          />
        </div>
      </div>

      {/* Stakes Breakdown */}
      {calculation && (
        <>
          <div className="space-y-3 mb-6">
            <h3 className="text-sm font-medium text-muted-foreground flex items-center gap-2">
              <Calculator className="w-4 h-4" />
              Optimal Stakes
            </h3>
            {calculation.legs.map((leg, idx) => (
              <div 
                key={idx}
                className="bg-secondary/80 rounded-xl p-4 border border-border/50"
              >
                <div className="flex items-center justify-between mb-2">
                  <span className="font-semibold text-foreground">
                    {opportunity.legs[idx].label}
                  </span>
                  <Badge variant="outline" className="font-mono">
                    {formatAmericanOdds(leg.odds)}
                  </Badge>
                </div>
                <div className="flex items-center justify-between text-sm">
                  <span className="text-muted-foreground">{leg.bookName}</span>
                  <div className="text-right">
                    <div className="font-mono font-bold text-lg text-foreground">
                      ${leg.stake.toFixed(2)}
                    </div>
                    <div className="text-xs text-muted-foreground">
                      Payout: ${leg.payout.toFixed(2)}
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>

          {/* Summary */}
          <div className="bg-gradient-to-r from-profit/10 to-profit/5 rounded-xl p-5 border border-profit/20">
            <div className="flex items-center gap-2 mb-4">
              <TrendingUp className="w-5 h-5 text-profit" />
              <span className="font-semibold text-foreground">Guaranteed Profit</span>
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <div className="text-sm text-muted-foreground mb-1">Profit</div>
                <div className="text-2xl font-mono font-bold text-profit">
                  {calculation.guaranteedProfit < 0 ? '-' : ''}${Math.abs(calculation.guaranteedProfit).toFixed(2)}
                </div>
              </div>
              <div>
                <div className="text-sm text-muted-foreground mb-1">ROI</div>
                <div className="text-2xl font-mono font-bold text-profit">
                  {calculation.roi >= 0 ? '+' : ''}{calculation.roi.toFixed(2)}%
                </div>
              </div>
            </div>
          </div>
        </>
      )}

      {/* Quick Amounts */}
      <div className="mt-6">
        <div className="text-sm text-muted-foreground mb-2">Quick amounts</div>
        <div className="flex gap-2 flex-wrap">
          {[50, 100, 250, 500, 1000].map((amount) => (
            <Button
              key={amount}
              variant="outline"
              size="sm"
              onClick={() => setBankroll(String(amount))}
              className={bankroll === String(amount) ? 'border-profit text-profit' : ''}
            >
              ${amount}
            </Button>
          ))}
        </div>
      </div>
    </div>
  );
}

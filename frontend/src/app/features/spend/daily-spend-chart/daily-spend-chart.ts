import { Component, computed, inject, input } from '@angular/core';

import { DaySpend } from '../../../core/api/api-client';
import { CurrencyStore } from '../../../core/currency/currency.store';
import { Bar, BarChart } from '../../../ui/bar-chart/bar-chart';
import { Card } from '../../../ui/card/card';

const dayLabel = new Intl.DateTimeFormat('en-IN', {
  day: 'numeric',
  month: 'short',
  timeZone: 'UTC',
});

@Component({
  selector: 'app-daily-spend-chart',
  imports: [BarChart, Card],
  template: `
    <ui-card heading="Daily spend — last 30 days">
      <div cardAction class="text-right">
        <p class="text-xs text-muted">30-day total</p>
        <p class="text-sm font-semibold tabular" data-testid="chart-total">{{ total() }}</p>
      </div>
      <ui-bar-chart
        [bars]="bars()"
        [format]="axisFormat()"
        label="LLM spend per day for the last 30 days"
      />
    </ui-card>
  `,
})
export class DailySpendChart {
  private readonly money = inject(CurrencyStore);
  readonly days = input<DaySpend[]>([]);

  protected readonly total = computed(() =>
    this.money.format(this.days().reduce((sum, d) => sum + d.total_inr, 0)),
  );
  protected readonly bars = computed<Bar[]>(() =>
    this.days().map((d) => ({
      label: dayLabel.format(new Date(`${d.date}T00:00:00Z`)),
      value: this.money.convert(d.total_inr),
      hint: `${this.money.format(d.total_inr)} · ${d.calls} ${d.calls === 1 ? 'call' : 'calls'}`,
    })),
  );
  /** Axis ticks: 3 significant digits in the display currency (₹0.0025, €12.5 …). */
  protected readonly axisFormat = computed(() => {
    const currency = this.money.active();
    const fmt = new Intl.NumberFormat(currency === 'EUR' ? 'en-IE' : 'en-IN', {
      style: 'currency',
      currency,
      maximumSignificantDigits: 3,
    });
    return (value: number) => fmt.format(value);
  });
}

import { Component, computed, input, inject } from '@angular/core';

import { CurrencyStore } from '../../../core/currency/currency.store';
import { ModelSpend, StepSpend } from '../../../core/api/api-client';
import { formatNumber } from '../../../core/format/inr';
import { Card } from '../../../ui/card/card';
import { Column, DataTable } from '../../../ui/data-table/data-table';

/** Spend by model and by pipeline step, side by side (this month). */
@Component({
  selector: 'app-spend-breakdown',
  imports: [Card, DataTable],
  host: { class: 'grid grid-cols-1 gap-4 lg:grid-cols-2' },
  template: `
    <ui-card heading="By model">
      <ui-data-table
        [columns]="modelColumns()"
        [rows]="byModel()"
        caption="Spend by model"
        emptyText="No LLM calls this month."
      />
    </ui-card>
    <ui-card heading="By pipeline step">
      <ui-data-table
        [columns]="stepColumns"
        [rows]="byStep()"
        caption="Spend by pipeline step"
        emptyText="No LLM calls this month."
      />
    </ui-card>
  `,
})
export class SpendBreakdown {
  protected readonly money = inject(CurrencyStore);
  readonly byModel = input<ModelSpend[]>([]);
  readonly byStep = input<StepSpend[]>([]);

  protected readonly modelColumns = computed<Column<ModelSpend>[]>(() => {
    const total = this.byModel().reduce((sum, m) => sum + m.total_inr, 0);
    return [
      { key: 'model', label: 'Model', value: (m) => m.model, mono: true },
      { key: 'calls', label: 'Calls', value: (m) => formatNumber(m.calls), align: 'right' },
      {
        key: 'tokens',
        label: 'Tokens in / out',
        value: (m) => `${formatNumber(m.prompt_tokens)} / ${formatNumber(m.completion_tokens)}`,
        align: 'right',
      },
      { key: 'inr', label: 'Cost', value: (m) => this.money.format(m.total_inr), align: 'right' },
      {
        key: 'share',
        label: 'Share',
        value: (m) => (total > 0 ? `${((m.total_inr / total) * 100).toFixed(0)} %` : '—'),
        align: 'right',
      },
    ];
  });

  protected readonly stepColumns: Column<StepSpend>[] = [
    { key: 'step', label: 'Step', value: (s) => s.step, mono: true },
    { key: 'calls', label: 'Calls', value: (s) => formatNumber(s.calls), align: 'right' },
    { key: 'inr', label: 'Cost', value: (s) => this.money.format(s.total_inr), align: 'right' },
    {
      key: 'ms',
      label: 'Avg latency',
      value: (s) => `${formatNumber(s.avg_latency_ms)} ms`,
      align: 'right',
    },
  ];
}

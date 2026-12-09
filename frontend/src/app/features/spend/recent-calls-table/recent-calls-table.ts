import { Component, computed, input, output, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { CurrencyStore } from '../../../core/currency/currency.store';
import { LlmCall } from '../../../core/api/api-client';
import { formatNumber } from '../../../core/format/inr';
import { Button } from '../../../ui/button/button';
import { Card } from '../../../ui/card/card';
import { Column, DataTable } from '../../../ui/data-table/data-table';
import { CallFilters } from '../spend.store';

const time = new Intl.DateTimeFormat('en-IN', { dateStyle: 'medium', timeStyle: 'short' });

function callColumns(money: CurrencyStore): Column<LlmCall>[] {
  return [
    { key: 'at', label: 'When', value: (c) => (c.at ? time.format(new Date(c.at)) : '') },
    { key: 'step', label: 'Step', value: (c) => c.step ?? '', mono: true },
    { key: 'model', label: 'Model', value: (c) => c.model ?? '', mono: true },
    {
      key: 'tokens',
      label: 'Tokens in / out',
      value: (c) =>
        `${formatNumber(c.prompt_tokens ?? 0)} / ${formatNumber(c.completion_tokens ?? 0)}`,
      align: 'right',
    },
    {
      key: 'ms',
      label: 'Latency',
      value: (c) => `${formatNumber(c.latency_ms ?? 0)} ms`,
      align: 'right',
    },
    {
      key: 'inr',
      label: 'Cost',
      value: (c) => money.format(c.cost_inr ?? 0, c.tokens_estimated ?? false),
      align: 'right',
    },
  ];
}

@Component({
  selector: 'app-recent-calls-table',
  imports: [FormsModule, Button, Card, DataTable],
  templateUrl: './recent-calls-table.html',
})
export class RecentCallsTable {
  protected readonly money = inject(CurrencyStore);
  readonly calls = input<LlmCall[]>([]);
  readonly models = input<string[]>([]);
  readonly steps = input<string[]>([]);
  readonly filters = input<CallFilters>({ model: '', step: '' });
  readonly hasMore = input(false);
  readonly filtersChange = output<CallFilters>();
  readonly loadMore = output<void>();

  protected readonly columns = callColumns(this.money);
  protected readonly anyEstimated = computed(() => this.calls().some((c) => c.tokens_estimated));

  protected setFilter(key: keyof CallFilters, value: string): void {
    this.filtersChange.emit({ ...this.filters(), [key]: value });
  }
}

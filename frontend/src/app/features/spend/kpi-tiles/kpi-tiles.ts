import { Component, computed, inject, input } from '@angular/core';
import {
  LucideActivity,
  LucideCalendarDays,
  LucideDynamicIcon,
  LucideMessageSquareText,
  LucideSun,
} from '@lucide/angular';

import { UsageSummary } from '../../../core/api/api-client';
import { CurrencyStore } from '../../../core/currency/currency.store';
import { formatNumber } from '../../../core/format/inr';
import { Skeleton } from '../../../ui/skeleton/skeleton';

@Component({
  selector: 'app-kpi-tiles',
  imports: [Skeleton, LucideDynamicIcon],
  host: { class: 'grid gap-4 sm:grid-cols-2 lg:grid-cols-4' },
  template: `
    @for (tile of tiles(); track tile.label) {
      <div
        class="group rounded-[var(--radius-lg)] border border-border bg-surface p-5 shadow-card
               transition-shadow hover:shadow-lift"
      >
        <div class="flex items-center justify-between">
          <p class="text-xs font-medium text-muted">{{ tile.label }}</p>
          <span class="grid size-8 place-items-center rounded-lg bg-accent-soft text-accent">
            <svg [lucideIcon]="tile.icon" class="size-4"></svg>
          </span>
        </div>
        @if (loading()) {
          <ui-skeleton class="mt-2 h-8 w-28" />
        } @else {
          <p
            class="mt-1 text-2xl font-semibold tracking-tight tabular"
            [class.text-brand]="$index === 1"
            [attr.data-testid]="'kpi-' + $index"
          >
            {{ tile.value }}
          </p>
        }
        <p class="mt-1 text-xs text-muted">{{ tile.hint }}</p>
      </div>
    }
  `,
})
export class KpiTiles {
  private readonly money = inject(CurrencyStore);
  readonly today = input<UsageSummary | null>(null);
  readonly month = input<UsageSummary | null>(null);
  readonly loading = input(false);

  protected readonly tiles = computed(() => {
    const today = this.today();
    const month = this.month();
    const est = (s: UsageSummary | null) => (s?.estimated_share ?? 0) > 0;
    const fmt = (inr: number | undefined, estimated = false) =>
      this.money.format(inr ?? 0, estimated);
    return [
      {
        label: 'Spend today',
        value: fmt(today?.total_inr, est(today)),
        hint: 'UTC day',
        icon: LucideSun,
      },
      {
        label: 'Spend this month',
        value: fmt(month?.total_inr, est(month)),
        hint: `Projected month-end ${fmt(month?.budget?.projected_inr)}`,
        icon: LucideCalendarDays,
      },
      {
        label: 'Avg per question',
        value: fmt(month?.avg_per_question_inr),
        hint: 'Answered questions this month',
        icon: LucideMessageSquareText,
      },
      {
        label: 'LLM calls this month',
        value: formatNumber(month?.calls ?? 0),
        hint: `Of the month's spend: index jobs ${fmt(month?.index_inr)}, evals ${fmt(month?.eval_inr)}`,
        icon: LucideActivity,
      },
    ];
  });
}

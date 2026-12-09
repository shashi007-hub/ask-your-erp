import { Injectable, inject, signal } from '@angular/core';

import {
  ApiClient,
  Budget,
  DaySpend,
  LlmCall,
  ModelSpend,
  StepSpend,
  UsageSummary,
} from '../../core/api/api-client';
import { isoDay } from '../../core/format/inr';
import { BudgetStatusStore } from '../../core/usage/budget-status.store';

const PAGE = 25;

export interface CallFilters {
  model: string;
  step: string;
}

/** Everything the Spend page shows. Month figures come from BudgetStatusStore (shared with the pill). */
@Injectable()
export class SpendStore {
  private readonly api = inject(ApiClient);
  readonly month = inject(BudgetStatusStore);

  readonly loading = signal(true);
  readonly error = signal<string | null>(null);
  readonly today = signal<UsageSummary | null>(null);
  readonly days = signal<DaySpend[]>([]);
  readonly byModel = signal<ModelSpend[]>([]);
  readonly byStep = signal<StepSpend[]>([]);
  readonly calls = signal<LlmCall[]>([]);
  readonly nextCursor = signal<string | null>(null);
  readonly filters = signal<CallFilters>({ model: '', step: '' });

  async load(): Promise<void> {
    this.loading.set(true);
    this.error.set(null);
    const now = new Date();
    const todayIso = isoDay(now);
    const from30 = isoDay(new Date(now.getTime() - 29 * 86_400_000));
    try {
      const [today, daily, models, steps] = await Promise.all([
        this.api.usageSummary({ from: todayIso, to: todayIso }),
        this.api.usageDaily({ from: from30, to: todayIso }),
        this.api.usageByModel(),
        this.api.usageByStep(),
        this.month.refresh(),
        this.loadCalls(),
      ]);
      this.today.set(today);
      this.days.set(daily.days);
      this.byModel.set(models.items);
      this.byStep.set(steps.items);
    } catch {
      this.error.set('Could not load spend data.');
    } finally {
      this.loading.set(false);
    }
  }

  async loadCalls(more = false): Promise<void> {
    const { model, step } = this.filters();
    const cursor = more ? this.nextCursor() : null;
    const page = await this.api.usageCalls({ limit: PAGE, cursor, model, step });
    this.calls.update((rows) => (more ? [...rows, ...page.items] : page.items));
    this.nextCursor.set(page.next_cursor ?? null);
  }

  async setFilters(filters: CallFilters): Promise<void> {
    this.filters.set(filters);
    await this.loadCalls();
  }

  async saveBudget(budget: Budget): Promise<void> {
    await this.api.putBudget(budget);
    await this.month.refresh();
  }
}

import { Component, OnInit, computed, inject } from '@angular/core';

import { Budget } from '../../core/api/api-client';
import { AuthStore } from '../../core/auth/auth.store';
import { ToastService } from '../../ui/toast/toast.service';
import { BudgetMeter } from './budget-meter/budget-meter';
import { DailySpendChart } from './daily-spend-chart/daily-spend-chart';
import { KpiTiles } from './kpi-tiles/kpi-tiles';
import { RecentCallsTable } from './recent-calls-table/recent-calls-table';
import { SpendBreakdown } from './spend-breakdown/spend-breakdown';
import { CallFilters, SpendStore } from './spend.store';

@Component({
  selector: 'app-spend-page',
  imports: [BudgetMeter, DailySpendChart, KpiTiles, RecentCallsTable, SpendBreakdown],
  providers: [SpendStore],
  template: `
    <header class="mb-8">
      <p class="text-xs font-medium uppercase tracking-wider text-accent">Expense tracker</p>
      <h1 class="mt-1 text-3xl font-semibold tracking-tight">LLM spend</h1>
      <p class="mt-1 text-sm text-muted">
        Every model call is priced and stored in ₹ (excl. GST). Switch ₹ / € in the top bar.
      </p>
    </header>

    @if (store.error()) {
      <p role="alert" class="mb-4 text-sm text-danger">{{ store.error() }}</p>
    }

    <div class="flex flex-col gap-4">
      <app-kpi-tiles
        [today]="store.today()"
        [month]="store.month.summary()"
        [loading]="store.loading()"
      />
      <app-budget-meter
        [summary]="store.month.summary()"
        [canEdit]="auth.isAdmin()"
        (save)="saveBudget($event)"
      />
      <app-daily-spend-chart [days]="store.days()" />
      <app-spend-breakdown [byModel]="store.byModel()" [byStep]="store.byStep()" />
      <app-recent-calls-table
        [calls]="store.calls()"
        [models]="models()"
        [steps]="steps()"
        [filters]="store.filters()"
        [hasMore]="store.nextCursor() !== null"
        (filtersChange)="setFilters($event)"
        (loadMore)="loadMore()"
      />
    </div>
  `,
})
export class SpendPage implements OnInit {
  protected readonly store = inject(SpendStore);
  protected readonly auth = inject(AuthStore);
  private readonly toast = inject(ToastService);

  protected readonly models = computed(() => this.store.byModel().map((m) => m.model));
  protected readonly steps = computed(() => this.store.byStep().map((s) => s.step));

  ngOnInit(): void {
    void this.store.load();
  }

  protected async saveBudget(budget: Budget): Promise<void> {
    try {
      await this.store.saveBudget(budget);
      this.toast.show('Budget saved.', 'success');
    } catch {
      this.toast.error('Could not save the budget.');
    }
  }

  protected async setFilters(filters: CallFilters): Promise<void> {
    await this.store.setFilters(filters).catch(() => this.toast.error('Could not load calls.'));
  }

  protected async loadMore(): Promise<void> {
    await this.store.loadCalls(true).catch(() => this.toast.error('Could not load more calls.'));
  }
}

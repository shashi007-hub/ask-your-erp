import { Component, OnInit, computed, inject } from '@angular/core';
import { RouterLink } from '@angular/router';

import { CurrencyStore } from '../../core/currency/currency.store';
import { BudgetStatusStore } from '../../core/usage/budget-status.store';

const TONE_CLASS = {
  ok: 'border-border text-text',
  warning: 'border-warning/40 bg-warning/10 text-warning',
  danger: 'border-danger/40 bg-danger/10 text-danger',
} as const;

/** Month-to-date LLM spend and budget %, on every page. Amber ≥ 80 %, red ≥ 100 %. */
@Component({
  selector: 'app-spend-pill',
  imports: [RouterLink],
  template: `
    <a
      routerLink="/spend"
      class="inline-flex h-8 items-center gap-2 rounded-full border px-3 text-xs font-medium tabular
             transition-colors hover:bg-surface-2"
      [class]="toneClass()"
      [attr.aria-label]="'LLM spend this month: ' + amount() + ', ' + pct() + ' of budget'"
      data-testid="spend-pill"
    >
      <span>{{ amount() }}</span>
      <span class="text-muted">·</span>
      <span>{{ pct() }}</span>
      @if (store.tone() !== 'ok') {
        <span class="sr-only"
          >— budget {{ store.tone() === 'danger' ? 'reached' : 'nearly used' }}</span
        >
      }
    </a>
  `,
})
export class SpendPill implements OnInit {
  protected readonly money = inject(CurrencyStore);
  protected readonly store = inject(BudgetStatusStore);
  protected readonly amount = computed(() =>
    this.money.format(this.store.usedInr(), this.store.estimated()),
  );
  protected readonly pct = computed(() => `${this.store.usedPct().toFixed(1)} %`);
  protected readonly toneClass = computed(() => TONE_CLASS[this.store.tone()]);

  ngOnInit(): void {
    void this.store.refresh();
  }
}

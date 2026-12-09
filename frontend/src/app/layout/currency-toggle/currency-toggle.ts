import { Component, OnInit, computed, inject } from '@angular/core';

import { CurrencyStore, DisplayCurrency } from '../../core/currency/currency.store';

/** Segmented ₹ | € switch. Hover shows the conversion rate and its date. */
@Component({
  selector: 'app-currency-toggle',
  template: `
    <div
      role="group"
      aria-label="Display currency"
      class="inline-flex h-8 items-center rounded-full border border-border bg-surface-2 p-0.5 text-xs"
      [attr.title]="rateHint()"
      data-testid="currency-toggle"
    >
      @for (option of options; track option.code) {
        <button
          type="button"
          class="h-7 min-w-8 rounded-full px-2.5 font-semibold transition-colors"
          [class]="
            store.active() === option.code
              ? 'bg-brand text-white shadow-sm'
              : 'text-muted hover:text-text'
          "
          [attr.aria-pressed]="store.active() === option.code"
          [attr.aria-label]="option.label"
          [disabled]="option.code === 'EUR' && !store.eurRate()"
          (click)="store.selected.set(option.code)"
        >
          {{ option.symbol }}
        </button>
      }
    </div>
  `,
})
export class CurrencyToggle implements OnInit {
  protected readonly store = inject(CurrencyStore);
  protected readonly options: { code: DisplayCurrency; symbol: string; label: string }[] = [
    { code: 'INR', symbol: '₹', label: 'Show amounts in rupees' },
    { code: 'EUR', symbol: '€', label: 'Show amounts in euros' },
  ];
  protected readonly rateHint = computed(() => {
    const r = this.store.eurRate();
    return r ? `1 € = ₹${r.inr_per_unit} · ${r.source}, ${r.as_of}` : 'Euro rate not loaded';
  });

  ngOnInit(): void {
    void this.store.load();
  }
}

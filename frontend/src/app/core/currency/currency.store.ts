import { Injectable, computed, effect, inject, signal } from '@angular/core';

import { ApiClient, CurrencyRate } from '../api/api-client';
import { formatMoney } from '../format/inr';

export type DisplayCurrency = 'INR' | 'EUR';
const KEY = 'erp-ask-currency';

/**
 * Display currency for every money amount in the UI. Costs are stored in INR; EUR is a
 * display-only conversion at the rate in config/pricing.yaml (served by /api/usage/currencies).
 */
@Injectable({ providedIn: 'root' })
export class CurrencyStore {
  private readonly api = inject(ApiClient);
  private loading: Promise<void> | null = null;

  readonly selected = signal<DisplayCurrency>(localStorage.getItem(KEY) === 'EUR' ? 'EUR' : 'INR');
  readonly rates = signal<CurrencyRate[]>([]);
  readonly eurRate = computed(() => this.rates().find((r) => r.code === 'EUR') ?? null);
  /** What is actually shown: EUR only once its rate is known. */
  readonly active = computed<DisplayCurrency>(() =>
    this.selected() === 'EUR' && this.eurRate() ? 'EUR' : 'INR',
  );

  constructor() {
    effect(() => localStorage.setItem(KEY, this.selected()));
  }

  load(): Promise<void> {
    this.loading ??= this.api
      .currencies()
      .then((c) => this.rates.set(c.rates))
      .catch(() => {
        this.loading = null; // retry next time; INR keeps working meanwhile
      });
    return this.loading;
  }

  toggle(): void {
    this.selected.update((c) => (c === 'INR' ? 'EUR' : 'INR'));
  }

  /** Convert an INR amount to the display currency (for charts and maths). */
  convert(inr: number): number {
    const rate = this.eurRate();
    return this.active() === 'EUR' && rate ? inr / rate.inr_per_unit : inr;
  }

  format(inr: number, estimated = false): string {
    return formatMoney(this.convert(inr), this.active(), estimated);
  }
}

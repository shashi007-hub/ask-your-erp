import { Injectable, computed, inject, signal } from '@angular/core';

import { ApiClient, UsageSummary } from '../api/api-client';
import { meterTone } from '../../ui/meter/meter';

/** Month-to-date spend vs budget. Shared by the spend pill and the Spend page. */
@Injectable({ providedIn: 'root' })
export class BudgetStatusStore {
  private readonly api = inject(ApiClient);
  readonly summary = signal<UsageSummary | null>(null);

  readonly usedInr = computed(() => this.summary()?.budget?.used_inr ?? 0);
  readonly usedPct = computed(() => this.summary()?.budget?.used_pct ?? 0);
  readonly tone = computed(() => meterTone(this.usedPct()));
  readonly estimated = computed(() => (this.summary()?.estimated_share ?? 0) > 0);

  /** Call after anything that may have spent money (e.g. an answered question). */
  async refresh(): Promise<void> {
    try {
      this.summary.set(await this.api.usageSummary());
    } catch {
      // The pill is informational; a failed refresh keeps the last value.
    }
  }
}

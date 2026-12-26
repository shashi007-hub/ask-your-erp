import { Component, computed, input, output, signal, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { LucidePencil } from '@lucide/angular';

import { CurrencyStore } from '../../../core/currency/currency.store';
import { Budget, UsageSummary } from '../../../core/api/api-client';
import { Button } from '../../../ui/button/button';
import { Card } from '../../../ui/card/card';
import { Input } from '../../../ui/input/input';
import { Meter } from '../../../ui/meter/meter';

@Component({
  selector: 'app-budget-meter',
  imports: [FormsModule, Button, Card, Input, Meter, LucidePencil],
  templateUrl: './budget-meter.html',
})
export class BudgetMeter {
  protected readonly money = inject(CurrencyStore);
  readonly summary = input<UsageSummary | null>(null);
  readonly canEdit = input(false); // the backend allows admins only
  readonly save = output<Budget>();

  protected readonly editing = signal(false);
  protected readonly draftAmount = signal(0);
  protected readonly draftHardStop = signal(true);

  protected readonly budget = computed(() => this.summary()?.budget);
  protected readonly used = computed(() => this.money.format(this.budget()?.used_inr ?? 0));
  protected readonly limit = computed(() => this.money.format(this.budget()?.monthly_inr ?? 0));
  protected readonly pct = computed(() => this.budget()?.used_pct ?? 0);
  protected readonly projected = computed(
    () => this.money.format(this.budget()?.projected_inr ?? 0), // server: same number as the KPI tile
  );

  protected startEdit(): void {
    this.draftAmount.set(this.budget()?.monthly_inr ?? 0);
    this.draftHardStop.set(this.budget()?.hard_stop ?? true);
    this.editing.set(true);
  }

  protected submit(): void {
    const amount = Number(this.draftAmount());
    if (!Number.isFinite(amount) || amount < 0) return;
    this.save.emit({ monthly_inr: amount, hard_stop: this.draftHardStop() });
    this.editing.set(false);
  }
}

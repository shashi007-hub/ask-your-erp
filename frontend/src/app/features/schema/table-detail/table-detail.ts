import { Component, effect, inject, input, output, signal } from '@angular/core';

import { SchemaApi, TableDetail as Detail } from '../../../core/api/schema-api';
import { formatNumber } from '../../../core/format/inr';
import { Drawer } from '../../../ui/drawer/drawer';
import { Skeleton } from '../../../ui/skeleton/skeleton';

/** Drawer with one table: what it is, its columns (labels, code values, references), neighbours. */
@Component({
  selector: 'app-table-detail',
  imports: [Drawer, Skeleton],
  templateUrl: './table-detail.html',
})
export class TableDetail {
  private readonly api = inject(SchemaApi);
  readonly name = input<string | null>(null);
  readonly why = input<string | null>(null); // e.g. "retrieved · score 0.83" from the Ask page
  readonly closed = output<void>();
  readonly navigate = output<string>();
  protected readonly detail = signal<Detail | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly rows = (n: number) => (n < 0 ? 'not analysed' : `~${formatNumber(n)} rows`);

  constructor() {
    effect(() => {
      const name = this.name();
      this.detail.set(null);
      this.error.set(null);
      if (name) void this.load(name);
    });
  }

  private async load(name: string): Promise<void> {
    try {
      this.detail.set(await this.api.table(name));
    } catch {
      this.error.set('Could not load this table.');
    }
  }
}

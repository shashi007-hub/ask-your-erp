import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { LucideDatabase, LucideSearch } from '@lucide/angular';

import { IndexStatus, SchemaApi, TableSummary } from '../../core/api/schema-api';
import { focusSearchOnSlash } from '../../core/keyboard/focus-search';
import { formatNumber } from '../../core/format/inr';
import { EmptyState } from '../../ui/empty-state/empty-state';
import { Input } from '../../ui/input/input';
import { Skeleton } from '../../ui/skeleton/skeleton';
import { TableDetail } from './table-detail/table-detail';

const SEARCH_DELAY_MS = 250;

@Component({
  selector: 'app-schema-page',
  imports: [EmptyState, FormsModule, Input, LucideDatabase, LucideSearch, Skeleton, TableDetail],
  host: { '(document:keydown.slash)': 'onSlash($event)' },
  templateUrl: './schema.page.html',
})
export class SchemaPage implements OnInit {
  private readonly api = inject(SchemaApi);
  protected readonly query = signal('');
  protected readonly tables = signal<TableSummary[]>([]);
  protected readonly next = signal<string | null>(null);
  protected readonly loading = signal(true);
  protected readonly status = signal<IndexStatus | null>(null);
  protected readonly selected = signal<string | null>(null);
  protected readonly rows = (n: number) => (n < 0 ? '—' : formatNumber(n));
  private timer: ReturnType<typeof setTimeout> | undefined;

  ngOnInit(): void {
    void this.load();
    void this.api.status().then(
      (s) => this.status.set(s),
      () => undefined,
    );
  }

  protected onSlash(event: Event): void {
    focusSearchOnSlash(event, 'schema-search');
  }

  protected onQuery(value: string): void {
    this.query.set(value);
    clearTimeout(this.timer);
    this.timer = setTimeout(() => void this.load(), SEARCH_DELAY_MS);
  }

  protected async load(more = false): Promise<void> {
    this.loading.set(true);
    try {
      const page = await this.api.tables(this.query().trim(), more ? this.next() : null);
      this.tables.update((t) => (more ? [...t, ...page.items] : page.items));
      this.next.set(page.next_cursor);
    } finally {
      this.loading.set(false);
    }
  }
}

import { Component, computed, input, output } from '@angular/core';
import { LucideTable2 } from '@lucide/angular';

import { TableRef } from '../event-stream';

/** Chips for the tables the SQL writer saw (used ones first). Click one to see why it was picked. */
@Component({
  selector: 'app-tables-used',
  imports: [LucideTable2],
  template: `
    <div class="flex flex-wrap items-center gap-2" data-testid="tables-used">
      <span class="text-xs font-medium text-muted" title="Click a table to see its card and score">
        Tables the model saw
      </span>
      @for (t of ordered(); track t.name) {
        <button
          type="button"
          class="inline-flex items-center gap-1 rounded-md border px-2 py-0.5 font-mono text-[11px]
                 transition-colors hover:border-accent"
          [class]="
            t.used ? 'border-accent/40 bg-accent-soft text-accent' : 'border-border text-muted'
          "
          [title]="
            (t.used ? 'Used by the SQL' : 'Shown to the model, not used') + ' · score ' + t.score
          "
          (click)="selected.emit(t.name)"
        >
          <svg lucideTable2 class="size-3"></svg>{{ t.name }}
        </button>
      }
    </div>
  `,
})
export class TablesUsed {
  readonly tables = input<TableRef[]>([]);
  readonly sql = input<string | null>(null);
  readonly limit = input(15);
  readonly selected = output<string>();

  protected readonly ordered = computed(() => {
    const sql = (this.sql() ?? '').toLowerCase();
    const marked = this.tables().map((t) => ({ ...t, used: usesTable(sql, t.name) }));
    const used = marked.filter((t) => t.used);
    return [...used, ...marked.filter((t) => !t.used)].slice(
      0,
      Math.max(this.limit(), used.length),
    );
  });
}

export function usesTable(sql: string, table: string): boolean {
  return new RegExp(`\\b${table.toLowerCase()}\\b`).test(sql);
}

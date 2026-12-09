import { Component, computed, effect, inject, input, output, signal } from '@angular/core';
import { Router } from '@angular/router';
import { LucideRotateCcw } from '@lucide/angular';

import { QuestionDetail, QuestionsApi } from '../../../core/api/questions-api';
import { CurrencyStore } from '../../../core/currency/currency.store';
import { Drawer } from '../../../ui/drawer/drawer';
import { Skeleton } from '../../../ui/skeleton/skeleton';
import { ToastService } from '../../../ui/toast/toast.service';
import { PipelineEvents, ResultColumn, TableRef } from '../../ask/event-stream';
import { ResultTable } from '../../ask/result-table/result-table';
import { SqlPanel } from '../../ask/sql-panel/sql-panel';
import { TablesUsed } from '../../ask/tables-used/tables-used';

/** A past question in a drawer: answer, stored result, SQL, tables, cost; re-run opens Ask. */
@Component({
  selector: 'app-question-detail',
  imports: [Drawer, LucideRotateCcw, ResultTable, Skeleton, SqlPanel, TablesUsed],
  templateUrl: './question-detail.html',
})
export class QuestionDetailPanel {
  private readonly api = inject(QuestionsApi);
  private readonly router = inject(Router);
  private readonly toast = inject(ToastService);
  protected readonly money = inject(CurrencyStore);

  readonly id = input<string | null>(null);
  readonly closed = output<void>();
  protected readonly detail = signal<QuestionDetail | null>(null);

  protected readonly result = computed<PipelineEvents['result'] | null>(() => {
    const d = this.detail();
    if (!d?.columns || !d.rows) return null;
    const columns = d.columns.map((c) => ({
      name: c.name ?? '',
      type: (c.type ?? 'text') as ResultColumn['type'],
    }));
    return {
      columns,
      rows: d.rows,
      row_count: d.row_count ?? d.rows.length,
      truncated: !!d.truncated,
    };
  });
  protected readonly subtitle = computed(() => {
    const d = this.detail();
    if (!d) return '';
    const cost = d.cost_inr == null ? '—' : this.money.format(d.cost_inr);
    const time = d.latency_ms == null ? '' : ` · ${(d.latency_ms / 1000).toFixed(1)} s`;
    return `${d.status} · ${cost}${time}`;
  });
  protected readonly tables = computed(() => (this.detail()?.tables ?? []) as TableRef[]);
  protected readonly csvUrl = computed(() => (this.id() ? this.api.csvUrl(this.id()!) : ''));

  constructor() {
    effect(() => {
      const id = this.id();
      this.detail.set(null);
      if (id) void this.api.get(id).then((d) => this.detail.set(d));
    });
  }

  protected async rerun(): Promise<void> {
    const d = this.detail();
    if (!d) return;
    try {
      const id = await this.api.rerun(d.id);
      await this.router.navigate(['/ask'], { queryParams: { id, q: d.question } });
    } catch {
      this.toast.error('Could not re-run this question.');
    }
  }
}

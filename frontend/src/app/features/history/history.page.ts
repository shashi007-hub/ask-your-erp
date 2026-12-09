import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { LucideHistory, LucideSearch } from '@lucide/angular';

import { QuestionSummary, QuestionsApi } from '../../core/api/questions-api';
import { focusSearchOnSlash } from '../../core/keyboard/focus-search';
import { CurrencyStore } from '../../core/currency/currency.store';
import { Badge, BadgeTone } from '../../ui/badge/badge';
import { EmptyState } from '../../ui/empty-state/empty-state';
import { Input } from '../../ui/input/input';
import { Skeleton } from '../../ui/skeleton/skeleton';
import { QuestionDetailPanel } from './question-detail/question-detail';

const SEARCH_DELAY_MS = 250;
const TONE: Record<string, BadgeTone> = {
  answered: 'success',
  refused: 'warning',
  failed: 'danger',
  running: 'accent',
};

/** Every question the user asked: search, status, cost; open one to see its answer or re-run it. */
@Component({
  selector: 'app-history-page',
  imports: [
    Badge,
    EmptyState,
    FormsModule,
    Input,
    LucideHistory,
    LucideSearch,
    QuestionDetailPanel,
    Skeleton,
  ],
  host: { '(document:keydown.slash)': 'onSlash($event)' },
  templateUrl: './history.page.html',
})
export class HistoryPage implements OnInit {
  private readonly api = inject(QuestionsApi);
  private readonly money = inject(CurrencyStore);
  protected readonly query = signal('');
  protected readonly items = signal<QuestionSummary[]>([]);
  protected readonly next = signal<string | null>(null);
  protected readonly loading = signal(true);
  protected readonly selected = signal<string | null>(null);
  protected readonly empty = computed(() => !this.loading() && this.items().length === 0);
  protected readonly tone = (status: string): BadgeTone => TONE[status] ?? 'neutral';
  private timer: ReturnType<typeof setTimeout> | undefined;

  ngOnInit(): void {
    void this.load();
  }

  protected onSlash(event: Event): void {
    focusSearchOnSlash(event, 'history-search');
  }

  protected onQuery(value: string): void {
    this.query.set(value);
    clearTimeout(this.timer);
    this.timer = setTimeout(() => void this.load(), SEARCH_DELAY_MS);
  }

  protected cost(q: QuestionSummary): string {
    return q.cost_inr === null || q.cost_inr === undefined ? '—' : this.money.format(q.cost_inr);
  }

  protected when(iso: string): string {
    return new Date(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
  }

  protected async load(more = false): Promise<void> {
    this.loading.set(true);
    try {
      const page = await this.api.list(25, more ? this.next() : null, this.query().trim());
      this.items.update((all) => (more ? [...all, ...page.items] : page.items));
      this.next.set(page.next_cursor ?? null);
    } finally {
      this.loading.set(false);
    }
  }
}

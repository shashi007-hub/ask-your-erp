import { Component, computed, inject, input, signal } from '@angular/core';
import { LucideSparkles, LucideThumbsDown, LucideThumbsUp } from '@lucide/angular';

import { QuestionsApi } from '../../../core/api/questions-api';
import { CurrencyStore } from '../../../core/currency/currency.store';
import { formatNumber } from '../../../core/format/inr';
import { ToastService } from '../../../ui/toast/toast.service';
import { PipelineEvents } from '../event-stream';

@Component({
  selector: 'app-answer-card',
  imports: [LucideSparkles, LucideThumbsDown, LucideThumbsUp],
  templateUrl: './answer-card.html',
})
export class AnswerCard {
  private readonly api = inject(QuestionsApi);
  private readonly money = inject(CurrencyStore);
  private readonly toast = inject(ToastService);

  readonly questionId = input.required<string>();
  readonly answer = input.required<PipelineEvents['answer']>();
  readonly refused = input(false);
  protected readonly rated = signal<1 | -1 | null>(null);
  protected readonly commented = signal(false);

  protected readonly meta = computed(() => {
    const a = this.answer();
    const tokens = formatNumber(a.tokens.prompt + a.tokens.completion);
    return `${this.money.format(a.cost_inr)} · ${tokens} tokens · ${(a.latency_ms / 1000).toFixed(1)} s`;
  });

  protected async sendComment(text: string): Promise<void> {
    if (!text.trim()) return;
    try {
      await this.api.feedback(this.questionId(), -1, text.trim());
      this.commented.set(true);
      this.toast.show('Thanks — that helps us fix it.', 'success');
    } catch {
      this.toast.error('Could not save your comment.');
    }
  }

  protected async rate(rating: 1 | -1): Promise<void> {
    try {
      await this.api.feedback(this.questionId(), rating);
      this.rated.set(rating);
      this.toast.show('Thanks — feedback saved.', 'success');
    } catch {
      this.toast.error('Could not save feedback.');
    }
  }
}

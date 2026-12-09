import { Injectable, computed, inject, signal } from '@angular/core';

import { QuestionsApi } from '../../core/api/questions-api';
import { BudgetStatusStore } from '../../core/usage/budget-status.store';
import {
  EventHandler,
  PipelineEvents,
  StageName,
  TableRef,
  openQuestionStream,
} from './event-stream';

export type StageState = 'pending' | 'active' | 'done' | 'failed';
export const STAGES: StageName[] = [
  'retrieving',
  'generating',
  'validating',
  'executing',
  'summarizing',
];

/** State of the question on the Ask page, fed by the SSE stream. */
@Injectable()
export class AskStore {
  private readonly api = inject(QuestionsApi);
  private readonly budget = inject(BudgetStatusStore);
  private close: (() => void) | null = null;

  readonly questionId = signal<string | null>(null);
  readonly question = signal('');
  readonly current = signal<StageName | null>(null);
  readonly finished = signal<Set<StageName>>(new Set());
  readonly attempt = signal(1);
  readonly tables = signal<TableRef[]>([]);
  readonly sql = signal<string | null>(null);
  readonly retries = signal<PipelineEvents['retry'][]>([]);
  readonly result = signal<PipelineEvents['result'] | null>(null);
  readonly answer = signal<PipelineEvents['answer'] | null>(null);
  readonly error = signal<PipelineEvents['error'] | null>(null);
  readonly status = signal<'idle' | 'running' | PipelineEvents['done']['status']>('idle');
  readonly running = computed(() => this.status() === 'running');

  stageState(stage: StageName): StageState {
    if (this.finished().has(stage)) return 'done';
    if (this.current() !== stage) return 'pending';
    return this.status() === 'failed' ? 'failed' : 'active';
  }

  async ask(question: string): Promise<void> {
    this.reset();
    this.question.set(question);
    this.status.set('running');
    try {
      const id = await this.api.ask(question);
      this.questionId.set(id);
      this.close = openQuestionStream(id, this.onEvent);
    } catch (err) {
      this.status.set('failed');
      this.error.set({ code: 'request_failed', message: errorMessage(err), stage: null });
    }
  }

  /** Watch a question that was already started (a re-run from History). */
  follow(id: string, question: string): void {
    this.reset();
    this.question.set(question);
    this.status.set('running');
    this.questionId.set(id);
    this.close = openQuestionStream(id, this.onEvent);
  }

  reset(): void {
    this.close?.();
    this.close = null;
    this.questionId.set(null);
    this.current.set(null);
    this.finished.set(new Set());
    this.attempt.set(1);
    this.tables.set([]);
    this.sql.set(null);
    this.retries.set([]);
    this.result.set(null);
    this.answer.set(null);
    this.error.set(null);
    this.status.set('idle');
  }

  private readonly onEvent: EventHandler = (type, data) => {
    const d = data as PipelineEvents[typeof type];
    switch (type) {
      case 'stage':
        return this.enterStage(d as PipelineEvents['stage']);
      case 'retrieval':
        return this.tables.set((d as PipelineEvents['retrieval']).tables);
      case 'sql':
        return this.sql.set((d as PipelineEvents['sql']).sql);
      case 'retry':
        return this.retries.update((r) => [...r, d as PipelineEvents['retry']]);
      case 'result':
        return this.result.set(d as PipelineEvents['result']);
      case 'answer':
        return this.answer.set(d as PipelineEvents['answer']);
      case 'error':
        return this.error.set(d as PipelineEvents['error']);
      case 'done':
        return this.finish(d as PipelineEvents['done']);
    }
  };

  private enterStage({ stage, attempt }: PipelineEvents['stage']): void {
    const previous = this.current();
    if (attempt > this.attempt()) {
      // A retry restarts generation: generating/validating/executing are open again.
      this.finished.update((s) => new Set([...s].filter((x) => x === 'retrieving')));
    } else if (previous) {
      this.finished.update((s) => new Set(s).add(previous));
    }
    this.attempt.set(attempt);
    this.current.set(stage);
  }

  private finish({ status }: PipelineEvents['done']): void {
    const last = this.current();
    if (status !== 'failed' && last) this.finished.update((s) => new Set(s).add(last));
    this.status.set(status);
    this.close = null;
    void this.budget.refresh(); // the spend pill shows what this question cost
  }
}

function errorMessage(err: unknown): string {
  const body = (err as { error?: { error?: { message?: string } } })?.error?.error;
  return body?.message ?? 'Could not send the question.';
}

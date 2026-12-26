import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { LucideCircleAlert } from '@lucide/angular';

import { QuestionsApi } from '../../core/api/questions-api';
import { TableDetail } from '../schema/table-detail/table-detail';
import { AnswerCard } from './answer-card/answer-card';
import { AskStore, STAGES } from './ask.store';
import { PipelineProgress } from './pipeline-progress/pipeline-progress';
import { QuestionComposer } from './question-composer/question-composer';
import { ResultTable } from './result-table/result-table';
import { Showcase } from './showcase/showcase';
import { SqlPanel } from './sql-panel/sql-panel';
import { TablesUsed } from './tables-used/tables-used';

@Component({
  selector: 'app-ask-page',
  imports: [
    AnswerCard,
    LucideCircleAlert,
    PipelineProgress,
    QuestionComposer,
    ResultTable,
    Showcase,
    SqlPanel,
    TableDetail,
    TablesUsed,
  ],
  providers: [AskStore],
  templateUrl: './ask.page.html',
})
export class AskPage implements OnInit {
  protected readonly store = inject(AskStore);
  private readonly api = inject(QuestionsApi);
  private readonly route = inject(ActivatedRoute);

  protected readonly stages = computed(() => {
    this.store.finished();
    this.store.current();
    this.store.status();
    return STAGES.map((stage) => ({ stage, state: this.store.stageState(stage) }));
  });
  protected readonly csvUrl = computed(() => {
    const id = this.store.questionId();
    return id ? this.api.csvUrl(id) : '';
  });

  protected readonly inspected = signal<string | null>(null);
  protected readonly why = computed(() => {
    const ref = this.store.tables().find((t) => t.name === this.inspected());
    return ref ? `${ref.reason} · score ${ref.score}` : null;
  });

  ngOnInit(): void {
    const params = this.route.snapshot.queryParamMap;
    const id = params.get('id');
    if (id) this.store.follow(id, params.get('q') ?? '');
  }

  protected ask(question: string): void {
    void this.store.ask(question);
  }
}

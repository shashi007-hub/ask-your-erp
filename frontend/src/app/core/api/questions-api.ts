import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import type { components } from './schema';

type Schemas = components['schemas'];
export type QuestionDetail = Schemas['QuestionDetail'];
export type QuestionSummary = Schemas['QuestionSummary'];
export interface QuestionPage {
  items: QuestionSummary[];
  next_cursor?: string | null;
}

/** /api/questions. Live progress comes from QuestionEventStream (SSE), not from here. */
@Injectable({ providedIn: 'root' })
export class QuestionsApi {
  private readonly http = inject(HttpClient);

  async ask(question: string, config = 'default'): Promise<string> {
    const res = await firstValueFrom(
      this.http.post<{ question_id: string }>('/api/questions', { question, config }),
    );
    return res.question_id;
  }

  get(id: string): Promise<QuestionDetail> {
    return firstValueFrom(this.http.get<QuestionDetail>(`/api/questions/${id}`));
  }

  list(limit = 20, cursor?: string | null, q?: string): Promise<QuestionPage> {
    let params = new HttpParams().set('limit', limit);
    if (cursor) params = params.set('cursor', cursor);
    if (q) params = params.set('q', q);
    return firstValueFrom(this.http.get<QuestionPage>('/api/questions', { params }));
  }

  async rerun(id: string): Promise<string> {
    const res = await firstValueFrom(
      this.http.post<{ question_id: string }>(`/api/questions/${id}/rerun`, {}),
    );
    return res.question_id;
  }

  feedback(id: string, rating: 1 | -1, comment?: string): Promise<unknown> {
    return firstValueFrom(this.http.post(`/api/questions/${id}/feedback`, { rating, comment }));
  }

  csvUrl(id: string): string {
    return `/api/questions/${id}/result.csv`;
  }
}

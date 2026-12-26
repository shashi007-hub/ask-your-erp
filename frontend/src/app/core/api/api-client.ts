import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import type { components } from './schema';

/** Types generated from docs/openapi.yaml (npm run api:gen). */
export type Schemas = components['schemas'];
export type User = Schemas['User'];
export type UsageSummary = Schemas['UsageSummary'];
export type Budget = Schemas['Budget'];
export type LlmCall = Schemas['LlmCall'];
export type Health = Schemas['Health'];
export type Currencies = Schemas['Currencies'];
export type CurrencyRate = Currencies['rates'][number];
export interface DaySpend {
  date: string;
  total_inr: number;
  calls: number;
}
export interface ModelSpend {
  model: string;
  calls: number;
  prompt_tokens: number;
  completion_tokens: number;
  total_inr: number;
}
export interface StepSpend {
  step: string;
  calls: number;
  total_inr: number;
  avg_latency_ms: number;
}
export interface Page<T> {
  items: T[];
  next_cursor?: string | null;
}
export interface DateRange {
  from?: string;
  to?: string;
}
export interface CallsQuery {
  limit?: number;
  cursor?: string | null;
  model?: string;
  step?: string;
}

function params(values: object): HttpParams {
  let p = new HttpParams();
  for (const [key, value] of Object.entries(values)) {
    if (value !== undefined && value !== null && value !== '') p = p.set(key, String(value));
  }
  return p;
}

/** Thin typed wrapper over HttpClient. Same-origin /api (dev proxy), cookie session. */
@Injectable({ providedIn: 'root' })
export class ApiClient {
  private readonly http = inject(HttpClient);

  private get<T>(path: string, query: object = {}): Promise<T> {
    return firstValueFrom(this.http.get<T>(`/api${path}`, { params: params(query) }));
  }

  login(username: string, password: string): Promise<User> {
    return firstValueFrom(this.http.post<User>('/api/auth/login', { username, password }));
  }
  /** A private guest account; the backend sets the session cookies. */
  enterAsGuest(): Promise<User> {
    return firstValueFrom(this.http.post<User>('/api/auth/guest', null));
  }
  logout(): Promise<unknown> {
    return firstValueFrom(this.http.post('/api/auth/logout', null));
  }
  me(): Promise<User> {
    return this.get('/auth/me');
  }
  health(): Promise<Health> {
    return this.get('/health');
  }

  usageSummary(range: DateRange = {}): Promise<UsageSummary> {
    return this.get('/usage/summary', range);
  }
  usageDaily(range: DateRange = {}): Promise<{ days: DaySpend[] }> {
    return this.get('/usage/daily', range);
  }
  usageByModel(range: DateRange = {}): Promise<{ items: ModelSpend[] }> {
    return this.get('/usage/by-model', range);
  }
  usageByStep(range: DateRange = {}): Promise<{ items: StepSpend[] }> {
    return this.get('/usage/by-step', range);
  }
  usageCalls(query: CallsQuery = {}): Promise<Page<LlmCall>> {
    return this.get('/usage/calls', query);
  }
  currencies(): Promise<Currencies> {
    return this.get('/usage/currencies');
  }
  getBudget(): Promise<Budget> {
    return this.get('/usage/budget');
  }
  putBudget(budget: Budget): Promise<Budget> {
    return firstValueFrom(this.http.put<Budget>('/api/usage/budget', budget));
  }
}

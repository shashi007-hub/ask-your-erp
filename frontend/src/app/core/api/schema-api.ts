import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

export interface TableSummary {
  name: string;
  label: string | null;
  description: string;
  column_count: number;
  row_count_estimate: number;
}
export interface TablePage {
  items: TableSummary[];
  next_cursor: string | null;
}
export interface TableColumn {
  name: string;
  type: string;
  description: string | null;
  references: string | null;
  values: string[];
}
export interface TableDetail {
  name: string;
  label: string | null;
  description: string;
  row_count_estimate: number;
  columns: TableColumn[];
  related: { table: string; via: string }[];
}
export interface IndexStatus {
  indexed: boolean;
  schema_hash: string;
  card_count: number;
  built_at: string | null;
}

/** /api/schema: the explorer's view of the indexed ERP schema. */
@Injectable({ providedIn: 'root' })
export class SchemaApi {
  private readonly http = inject(HttpClient);

  tables(q: string, cursor?: string | null, limit = 48): Promise<TablePage> {
    let params = new HttpParams().set('limit', limit);
    if (q) params = params.set('q', q);
    if (cursor) params = params.set('cursor', cursor);
    return firstValueFrom(this.http.get<TablePage>('/api/schema/tables', { params }));
  }

  table(name: string): Promise<TableDetail> {
    return firstValueFrom(
      this.http.get<TableDetail>(`/api/schema/tables/${encodeURIComponent(name)}`),
    );
  }

  status(): Promise<IndexStatus> {
    return firstValueFrom(this.http.get<IndexStatus>('/api/schema/status'));
  }
}

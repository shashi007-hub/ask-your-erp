import { ScrollingModule } from '@angular/cdk/scrolling';
import { Component, computed, input } from '@angular/core';
import { LucideDownload } from '@lucide/angular';

import { Card } from '../../../ui/card/card';
import { PipelineEvents, ResultColumn } from '../event-stream';

const ROW_PX = 36;
const number = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2 });

/** Displays a cell: numbers grouped, Odoo translated names in English, JSON compact. */
export function displayCell(value: unknown, type: ResultColumn['type']): string {
  if (value === null || value === undefined) return '—';
  if (type === 'number' && typeof value === 'number') return number.format(value);
  if (typeof value === 'object') {
    const english = (value as Record<string, unknown>)['en_US'];
    return typeof english === 'string' ? english : JSON.stringify(value);
  }
  return String(value);
}

@Component({
  selector: 'app-result-table',
  imports: [Card, ScrollingModule, LucideDownload],
  templateUrl: './result-table.html',
})
export class ResultTable {
  readonly result = input.required<PipelineEvents['result']>();
  readonly csvUrl = input.required<string>();
  protected readonly rowPx = ROW_PX;
  protected readonly gridTemplate = computed(
    () => `repeat(${this.result().columns.length}, minmax(9rem, 1fr))`,
  );
  protected readonly height = computed(() => Math.min(this.result().rows.length, 12) * ROW_PX);
  protected readonly display = displayCell;
}

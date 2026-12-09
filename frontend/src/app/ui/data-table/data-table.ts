import { Component, input } from '@angular/core';

export interface Column<T> {
  key: string;
  label: string;
  value: (row: T) => string;
  align?: 'left' | 'right';
  mono?: boolean;
}

/** Simple accessible table: proper <th scope>, right-aligned tabular numbers, empty state. */
@Component({
  selector: 'ui-data-table',
  host: { class: 'block overflow-x-auto' },
  template: `
    <table class="w-full text-sm">
      @if (caption()) {
        <caption class="sr-only">
          {{
            caption()
          }}
        </caption>
      }
      <thead>
        <tr class="border-b border-border text-left text-xs text-muted">
          @for (col of columns(); track col.key) {
            <th
              scope="col"
              class="px-3 py-2 font-medium"
              [class.text-right]="col.align === 'right'"
            >
              {{ col.label }}
            </th>
          }
        </tr>
      </thead>
      <tbody>
        @for (row of rows(); track $index) {
          <tr class="border-b border-border/60 last:border-0 hover:bg-surface-2/60">
            @for (col of columns(); track col.key) {
              <td
                class="px-3 py-2 tabular"
                [class.text-right]="col.align === 'right'"
                [class.font-mono]="col.mono"
              >
                {{ col.value(row) }}
              </td>
            }
          </tr>
        } @empty {
          <tr>
            <td class="px-3 py-8 text-center text-muted" [attr.colspan]="columns().length">
              {{ emptyText() }}
            </td>
          </tr>
        }
      </tbody>
    </table>
  `,
})
export class DataTable<T> {
  readonly columns = input.required<Column<T>[]>();
  readonly rows = input.required<T[]>();
  readonly caption = input('');
  readonly emptyText = input('Nothing here yet.');
}

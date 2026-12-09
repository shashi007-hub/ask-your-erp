import { Component, input } from '@angular/core';

/** Centered message for pages or panels with nothing to show yet. */
@Component({
  selector: 'ui-empty-state',
  host: {
    class:
      'flex flex-col items-center justify-center gap-2 rounded-[var(--radius-lg)] border ' +
      'border-dashed border-border px-6 py-16 text-center',
  },
  template: `
    <h2 class="text-base font-medium">{{ heading() }}</h2>
    <p class="max-w-md text-sm text-muted"><ng-content /></p>
  `,
})
export class EmptyState {
  readonly heading = input.required<string>();
}

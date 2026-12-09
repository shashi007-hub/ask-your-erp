import { Component, input } from '@angular/core';

/** Hairline-bordered surface. Optional heading and a right-aligned header slot ([cardAction]). */
@Component({
  selector: 'ui-card',
  host: {
    class: 'block rounded-[var(--radius-lg)] border border-border bg-surface shadow-card',
  },
  template: `
    @if (heading()) {
      <header class="flex items-center justify-between gap-3 px-5 pt-4">
        <h2 class="text-sm font-semibold tracking-tight">{{ heading() }}</h2>
        <ng-content select="[cardAction]" />
      </header>
    }
    <div class="p-5"><ng-content /></div>
  `,
})
export class Card {
  readonly heading = input<string>('');
}

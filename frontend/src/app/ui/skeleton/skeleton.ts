import { Component } from '@angular/core';

/** Loading placeholder. Size it with classes: <ui-skeleton class="h-6 w-24" />. */
@Component({
  selector: 'ui-skeleton',
  host: {
    class: 'block animate-pulse rounded-[var(--radius)] bg-surface-2',
    'aria-hidden': 'true',
  },
  template: ``,
})
export class Skeleton {}

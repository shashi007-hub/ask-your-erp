import { Component } from '@angular/core';

/** Keyboard key hint, e.g. <ui-kbd>⌘K</ui-kbd>. */
@Component({
  selector: 'ui-kbd',
  host: {
    class:
      'inline-flex h-5 min-w-5 items-center justify-center rounded border border-border ' +
      'bg-surface-2 px-1 font-mono text-[11px] text-muted',
  },
  template: `<kbd><ng-content /></kbd>`,
})
export class Kbd {}

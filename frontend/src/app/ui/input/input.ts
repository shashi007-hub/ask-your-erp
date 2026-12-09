import { Directive } from '@angular/core';

/** <input uiInput> — consistent field styling on a native input. */
@Directive({
  selector: 'input[uiInput]',
  host: {
    class:
      'h-10 w-full rounded-[var(--radius)] border border-border bg-surface px-3 text-sm ' +
      'text-text placeholder:text-muted transition-colors focus:border-accent focus:outline-none ' +
      'aria-[invalid=true]:border-danger',
  },
})
export class Input {}

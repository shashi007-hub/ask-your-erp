import { Component, ElementRef, effect, input, output, viewChild } from '@angular/core';
import { LucideX } from '@lucide/angular';

/** Right-hand panel over a dimmed page. Escape or the backdrop closes it; focus moves inside. */
@Component({
  selector: 'ui-drawer',
  imports: [LucideX],
  host: { '(document:keydown.escape)': 'open() && closed.emit()' },
  template: `
    @if (open()) {
      <button
        type="button"
        tabindex="-1"
        aria-label="Close panel"
        class="fixed inset-0 z-40 cursor-default bg-black/40 backdrop-blur-[2px]"
        (click)="closed.emit()"
      ></button>
      <aside
        #panel
        role="dialog"
        aria-modal="true"
        [attr.aria-label]="heading()"
        tabindex="-1"
        class="fixed inset-y-0 right-0 z-50 flex w-full max-w-xl flex-col border-l border-border
               bg-surface shadow-lift outline-none"
      >
        <header class="flex items-start justify-between gap-3 border-b border-border px-6 py-4">
          <div class="min-w-0">
            <h2 class="truncate text-lg font-semibold tracking-tight">{{ heading() }}</h2>
            <ng-content select="[drawerSubtitle]" />
          </div>
          <button
            type="button"
            class="grid size-8 place-items-center rounded-full text-muted hover:bg-surface-2"
            aria-label="Close"
            (click)="closed.emit()"
          >
            <svg lucideX class="size-4"></svg>
          </button>
        </header>
        <div class="flex-1 overflow-y-auto px-6 py-5"><ng-content /></div>
      </aside>
    }
  `,
})
export class Drawer {
  readonly open = input(false);
  readonly heading = input('');
  readonly closed = output<void>();
  private readonly panel = viewChild<ElementRef<HTMLElement>>('panel');

  constructor() {
    effect(() => this.panel()?.nativeElement.focus());
  }
}

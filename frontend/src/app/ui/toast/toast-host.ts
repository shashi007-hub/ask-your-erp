import { Component, inject } from '@angular/core';
import {
  LucideCircleAlert,
  LucideCircleCheck,
  LucideDynamicIcon,
  LucideInfo,
  LucideX,
} from '@lucide/angular';

import { ToastService } from './toast.service';

const ICONS = { info: LucideInfo, success: LucideCircleCheck, error: LucideCircleAlert };

@Component({
  selector: 'ui-toast-host',
  imports: [LucideDynamicIcon, LucideX],
  host: { class: 'pointer-events-none fixed right-4 bottom-4 z-50 flex w-80 flex-col gap-2' },
  template: `
    <div aria-live="polite" class="contents">
      @for (toast of toasts.toasts(); track toast.id) {
        <div
          class="pointer-events-auto flex items-start gap-3 rounded-[var(--radius)] border
                 border-border bg-surface p-3 text-sm shadow-sm"
          [attr.role]="toast.tone === 'error' ? 'alert' : 'status'"
        >
          <span
            class="mt-0.5 shrink-0"
            [class.text-danger]="toast.tone === 'error'"
            [class.text-success]="toast.tone === 'success'"
            [class.text-accent]="toast.tone === 'info'"
          >
            <svg [lucideIcon]="icons[toast.tone]" class="size-4"></svg>
          </span>
          <p class="flex-1">{{ toast.text }}</p>
          <button
            type="button"
            class="text-muted hover:text-text"
            aria-label="Dismiss"
            (click)="toasts.dismiss(toast.id)"
          >
            <svg lucideX class="size-4"></svg>
          </button>
        </div>
      }
    </div>
  `,
})
export class ToastHost {
  protected readonly toasts = inject(ToastService);
  protected readonly icons = ICONS;
}

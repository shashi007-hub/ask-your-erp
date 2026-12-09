import { Component, computed, input } from '@angular/core';

export type BadgeTone = 'neutral' | 'accent' | 'success' | 'warning' | 'danger';

const TONES: Record<BadgeTone, string> = {
  neutral: 'bg-surface-2 text-muted',
  accent: 'bg-accent-soft text-accent',
  success: 'bg-success/10 text-success',
  warning: 'bg-warning/10 text-warning',
  danger: 'bg-danger/10 text-danger',
};

/** Small label. Pair colour with text or an icon — colour is never the only signal. */
@Component({
  selector: 'ui-badge',
  host: { '[class]': 'classes()' },
  template: `<ng-content />`,
})
export class Badge {
  readonly tone = input<BadgeTone>('neutral');
  protected readonly classes = computed(
    () =>
      `inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ${TONES[this.tone()]}`,
  );
}

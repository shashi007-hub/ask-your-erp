import { Component, computed, input } from '@angular/core';

export type MeterTone = 'ok' | 'warning' | 'danger';

/** Amber from 80 %, red from 100 % (budget rules in docs/04 and docs/06). */
export function meterTone(pct: number): MeterTone {
  if (pct >= 100) return 'danger';
  if (pct >= 80) return 'warning';
  return 'ok';
}

const FILL: Record<MeterTone, string> = {
  ok: 'bg-brand',
  warning: 'bg-warning',
  danger: 'bg-danger',
};

@Component({
  selector: 'ui-meter',
  host: { class: 'block' },
  template: `
    <div
      class="h-2 w-full overflow-hidden rounded-full bg-surface-2"
      role="progressbar"
      [attr.aria-label]="label()"
      aria-valuemin="0"
      aria-valuemax="100"
      [attr.aria-valuenow]="clamped()"
    >
      <div
        class="h-full rounded-full transition-[width] duration-200"
        [class]="fill()"
        [style.width.%]="clamped()"
      ></div>
    </div>
  `,
})
export class Meter {
  readonly value = input.required<number>(); // percent, may exceed 100
  readonly label = input('Usage');
  protected readonly clamped = computed(() => Math.max(0, Math.min(100, this.value())));
  protected readonly fill = computed(() => FILL[meterTone(this.value())]);
}

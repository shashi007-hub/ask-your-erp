import {
  Component,
  DestroyRef,
  ElementRef,
  afterNextRender,
  computed,
  inject,
  input,
  signal,
} from '@angular/core';

export interface Bar {
  label: string;
  value: number;
  hint: string;
}
export interface PlacedBar extends Bar {
  x: number;
  y: number;
  height: number;
  width: number;
}
export interface Layout {
  bars: PlacedBar[];
  ticks: { value: number; y: number }[];
}

export const PLOT_HEIGHT = 180;
const GAP_RATIO = 0.25;

/** Smallest "round" number ≥ value: 1, 2, 2.5 or 5 × 10^k. Works for paise-sized amounts too. */
export function niceMax(value: number): number {
  if (value <= 0) return 1;
  const pow = 10 ** Math.floor(Math.log10(value));
  const step = [1, 2, 2.5, 5, 10].find((m) => m * pow >= value * (1 - 1e-9)) ?? 10;
  return Number((step * pow).toPrecision(12));
}

/** Bars scaled against a nice axis maximum, with 4 evenly spaced gridline ticks. */
export function placeBars(bars: Bar[], width: number, height = PLOT_HEIGHT): Layout {
  const top = niceMax(Math.max(0, ...bars.map((b) => b.value)));
  const slot = bars.length ? width / bars.length : 0;
  const barWidth = Math.max(1, slot * (1 - GAP_RATIO));
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((f) => ({ value: top * f, y: height - f * height }));
  return {
    ticks,
    bars: bars.map((bar, i) => {
      const h = bar.value > 0 ? Math.max(2, (bar.value / top) * height) : 0;
      return {
        ...bar,
        x: i * slot + (slot - barWidth) / 2,
        y: height - h,
        height: h,
        width: barWidth,
      };
    }),
  };
}

@Component({
  selector: 'ui-bar-chart',
  host: { class: 'block' },
  templateUrl: './bar-chart.html',
})
export class BarChart {
  readonly bars = input.required<Bar[]>();
  readonly label = input('Bar chart');
  /** Axis label formatter (e.g. currency). */
  readonly format = input<(value: number) => string>((v) => String(v));

  protected readonly height = PLOT_HEIGHT;
  protected readonly axisWidth = 72;
  protected readonly width = signal(600);
  protected readonly hovered = signal<PlacedBar | null>(null);
  protected readonly layout = computed(() =>
    placeBars(this.bars(), Math.max(0, this.width() - this.axisWidth)),
  );
  protected readonly xLabels = computed(() => {
    const bars = this.layout().bars;
    if (bars.length < 2) return bars;
    return [bars[0], bars[Math.floor(bars.length / 2)], bars[bars.length - 1]];
  });

  constructor() {
    const host = inject(ElementRef<HTMLElement>).nativeElement as HTMLElement;
    const destroyRef = inject(DestroyRef);
    afterNextRender(() => {
      if (typeof ResizeObserver === 'undefined') return;
      const observer = new ResizeObserver(([entry]) => this.width.set(entry.contentRect.width));
      observer.observe(host);
      destroyRef.onDestroy(() => observer.disconnect());
    });
  }

  protected tooltipLeft(bar: PlacedBar): number {
    const centre = this.axisWidth + bar.x + bar.width / 2;
    return Math.min(Math.max(centre, 80), this.width() - 80);
  }
}

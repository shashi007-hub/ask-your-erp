import { Component, input } from '@angular/core';
import { LucideCheck, LucideLoaderCircle, LucideX } from '@lucide/angular';

import { StageName } from '../event-stream';
import { StageState } from '../ask.store';

const LABEL: Record<StageName, string> = {
  retrieving: 'Finding tables',
  generating: 'Writing SQL',
  validating: 'Checking safety',
  executing: 'Running query',
  summarizing: 'Explaining',
};

/** Progress chips driven by `stage` events. A retry shows as "attempt n". */
@Component({
  selector: 'app-pipeline-progress',
  imports: [LucideCheck, LucideLoaderCircle, LucideX],
  template: `
    <ol
      class="flex flex-wrap items-center gap-2"
      aria-label="Progress"
      data-testid="pipeline-progress"
    >
      @for (s of stages(); track s.stage) {
        <li
          class="inline-flex h-8 items-center gap-1.5 rounded-full border px-3 text-xs font-medium transition-colors"
          [class]="chipClass(s.state)"
          [attr.aria-current]="s.state === 'active' ? 'step' : null"
        >
          @switch (s.state) {
            @case ('done') {
              <svg lucideCheck class="size-3.5"></svg>
            }
            @case ('active') {
              <svg lucideLoaderCircle class="size-3.5 animate-spin"></svg>
            }
            @case ('failed') {
              <svg lucideX class="size-3.5"></svg>
            }
            @default {
              <span class="size-1.5 rounded-full bg-current opacity-50"></span>
            }
          }
          {{ label(s.stage) }}
          <span class="sr-only">— {{ s.state }}</span>
        </li>
      }
      @if (attempt() > 1) {
        <li class="text-xs text-warning">attempt {{ attempt() }}</li>
      }
    </ol>
  `,
})
export class PipelineProgress {
  readonly stages = input.required<{ stage: StageName; state: StageState }[]>();
  readonly attempt = input(1);

  protected label(stage: StageName): string {
    return LABEL[stage];
  }

  protected chipClass(state: StageState): string {
    switch (state) {
      case 'done':
        return 'border-success/30 bg-success/10 text-success';
      case 'active':
        return 'border-accent/40 bg-accent-soft text-accent';
      case 'failed':
        return 'border-danger/40 bg-danger/10 text-danger';
      default:
        return 'border-border text-muted';
    }
  }
}

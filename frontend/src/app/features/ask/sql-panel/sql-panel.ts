import { Component, computed, inject, input, signal } from '@angular/core';
import { LucideCheck, LucideCopy } from '@lucide/angular';

import { Button } from '../../../ui/button/button';
import { Card } from '../../../ui/card/card';
import { ToastService } from '../../../ui/toast/toast.service';
import { TokenKind, highlightSql } from './sql-highlight';

const TOKEN_CLASS: Record<TokenKind, string> = {
  keyword: 'text-accent font-semibold',
  function: 'text-accent-2',
  string: 'text-success',
  number: 'text-warning',
  comment: 'text-muted italic',
  operator: 'text-muted',
  plain: '',
};

@Component({
  selector: 'app-sql-panel',
  imports: [Button, Card, LucideCheck, LucideCopy],
  template: `
    <ui-card heading="SQL that produced this answer">
      <button cardAction uiButton variant="ghost" size="sm" type="button" (click)="copy()">
        @if (copied()) {
          <svg lucideCheck class="size-3.5"></svg> Copied
        } @else {
          <svg lucideCopy class="size-3.5"></svg> Copy
        }
      </button>
      <pre
        class="overflow-x-auto rounded-[var(--radius)] bg-surface-2 p-4 font-mono text-[13px] leading-relaxed"
        data-testid="sql-panel"
      ><code>@for (t of tokens(); track $index) {<span [class]="classOf(t.kind)">{{ t.text }}</span>}</code></pre>
      <p class="mt-2 text-xs text-muted">
        Read-only: checked by the SQL validator and run as a database role that cannot write.
      </p>
    </ui-card>
  `,
})
export class SqlPanel {
  private readonly toast = inject(ToastService);
  readonly sql = input.required<string>();
  protected readonly tokens = computed(() => highlightSql(this.sql()));
  protected readonly copied = signal(false);

  protected classOf(kind: TokenKind): string {
    return TOKEN_CLASS[kind];
  }

  protected async copy(): Promise<void> {
    try {
      await navigator.clipboard.writeText(this.sql());
      this.copied.set(true);
      setTimeout(() => this.copied.set(false), 1500);
    } catch {
      this.toast.error('Could not copy to the clipboard.');
    }
  }
}

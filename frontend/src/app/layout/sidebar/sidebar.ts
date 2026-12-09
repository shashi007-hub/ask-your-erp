import { Component } from '@angular/core';
import { RouterLink, RouterLinkActive } from '@angular/router';
import {
  LucideDatabase,
  LucideDynamicIcon,
  LucideHistory,
  LucideMessageSquareText,
  LucideSparkles,
  LucideWallet,
} from '@lucide/angular';

const NAV = [
  { path: '/ask', label: 'Ask', icon: LucideMessageSquareText },
  { path: '/history', label: 'History', icon: LucideHistory },
  { path: '/schema', label: 'Schema', icon: LucideDatabase },
  { path: '/spend', label: 'Spend', icon: LucideWallet },
];

@Component({
  selector: 'app-sidebar',
  imports: [RouterLink, RouterLinkActive, LucideDynamicIcon, LucideSparkles],
  host: { class: 'flex h-full w-56 flex-col border-r border-border bg-surface px-3 py-4' },
  template: `
    <div class="mb-8 flex items-center gap-2.5 px-2">
      <span class="grid size-8 place-items-center rounded-lg bg-brand text-white shadow-lift">
        <svg lucideSparkles class="size-4"></svg>
      </span>
      <span class="leading-tight">
        <span class="block text-sm font-semibold">Ask Your ERP</span>
        <span class="block text-[11px] text-muted">Odoo demo company</span>
      </span>
    </div>
    <p class="mb-2 px-2 text-[11px] font-medium uppercase tracking-wider text-muted">Workspace</p>
    <nav aria-label="Main" class="flex flex-col gap-1">
      @for (item of nav; track item.path) {
        <a
          [routerLink]="item.path"
          routerLinkActive="bg-accent-soft !text-accent font-medium"
          ariaCurrentWhenActive="page"
          class="flex items-center gap-3 rounded-[var(--radius)] px-2 py-2 text-sm text-muted
                 transition-colors hover:bg-surface-2 hover:text-text"
        >
          <svg [lucideIcon]="item.icon" class="size-4"></svg>
          {{ item.label }}
        </a>
      }
    </nav>
    <p class="mt-auto px-2 text-[11px] leading-relaxed text-muted">
      Answers come from read-only SQL you can inspect. Every model call is priced.
    </p>
  `,
})
export class Sidebar {
  protected readonly nav = NAV;
}

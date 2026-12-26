import { Component } from '@angular/core';
import { RouterLink, RouterLinkActive } from '@angular/router';
import { LucideDynamicIcon } from '@lucide/angular';

import { NAV } from '../nav';

/** Phone navigation at the bottom of the screen; the sidebar replaces it from `md` up. */
@Component({
  selector: 'app-tab-bar',
  imports: [RouterLink, RouterLinkActive, LucideDynamicIcon],
  host: {
    class:
      'block shrink-0 border-t border-border bg-surface pb-[env(safe-area-inset-bottom)] md:hidden',
  },
  template: `
    <nav aria-label="Main" class="grid grid-cols-4">
      @for (item of nav; track item.path) {
        <a
          [routerLink]="item.path"
          routerLinkActive="!text-accent font-medium"
          ariaCurrentWhenActive="page"
          class="flex flex-col items-center gap-1 py-2.5 text-[11px] text-muted"
        >
          <svg [lucideIcon]="item.icon" class="size-5"></svg>
          {{ item.label }}
        </a>
      }
    </nav>
  `,
})
export class TabBar {
  protected readonly nav = NAV;
}

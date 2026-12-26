import { Component, inject } from '@angular/core';
import { Router } from '@angular/router';
import { LucideLogOut, LucideMoon, LucideSun } from '@lucide/angular';

import { AuthStore } from '../../core/auth/auth.store';
import { ThemeStore } from '../../core/theme/theme.store';
import { Button } from '../../ui/button/button';
import { ToastService } from '../../ui/toast/toast.service';
import { CurrencyToggle } from '../currency-toggle/currency-toggle';
import { SpendPill } from '../spend-pill/spend-pill';

@Component({
  selector: 'app-top-bar',
  imports: [Button, CurrencyToggle, SpendPill, LucideLogOut, LucideMoon, LucideSun],
  host: {
    class:
      'sticky top-0 z-10 flex h-14 items-center justify-end gap-2 border-b border-border ' +
      'bg-bg/70 px-4 backdrop-blur-md md:px-6',
  },
  template: `
    <app-spend-pill />
    <app-currency-toggle />
    <button
      uiButton
      variant="ghost"
      size="icon"
      type="button"
      (click)="theme.toggle()"
      [attr.aria-label]="
        theme.theme() === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'
      "
    >
      @if (theme.theme() === 'dark') {
        <svg lucideSun class="size-4"></svg>
      } @else {
        <svg lucideMoon class="size-4"></svg>
      }
    </button>
    @if (auth.isAdmin()) {
      <span class="mx-1 text-sm text-muted" data-testid="current-user">{{
        auth.user()?.username
      }}</span>
      <button uiButton variant="ghost" size="sm" type="button" (click)="logout()">
        <svg lucideLogOut class="size-4"></svg>
        Log out
      </button>
    }
  `,
})
export class TopBar {
  protected readonly auth = inject(AuthStore);
  protected readonly theme = inject(ThemeStore);
  private readonly router = inject(Router);
  private readonly toast = inject(ToastService);

  protected async logout(): Promise<void> {
    try {
      await this.auth.logout();
      await this.router.navigateByUrl('/ask', { onSameUrlNavigation: 'reload' });
    } catch {
      this.toast.error('Could not log out. Try again.');
    }
  }
}

import { HttpErrorResponse } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { LucideSparkles } from '@lucide/angular';

import { AuthStore } from '../../core/auth/auth.store';
import { Button } from '../../ui/button/button';
import { Input } from '../../ui/input/input';

function loginError(err: unknown): string {
  if (err instanceof HttpErrorResponse) {
    if (err.status === 429) return 'Too many attempts. Wait a minute and try again.';
    if (err.status === 401) return 'Invalid username or password.';
  }
  return 'Could not reach the server. Is the backend running?';
}

@Component({
  selector: 'app-login-page',
  imports: [FormsModule, RouterLink, Button, Input, LucideSparkles],
  templateUrl: './login.page.html',
})
export class LoginPage {
  private readonly auth = inject(AuthStore);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);

  protected readonly username = signal('');
  protected readonly password = signal('');
  protected readonly error = signal<string | null>(null);
  protected readonly busy = signal(false);

  protected async submit(): Promise<void> {
    if (this.busy()) return;
    this.busy.set(true);
    this.error.set(null);
    try {
      await this.auth.login(this.username(), this.password());
      const next = this.route.snapshot.queryParamMap.get('next');
      await this.router.navigateByUrl(next?.startsWith('/') ? next : '/');
    } catch (err) {
      this.error.set(loginError(err));
    } finally {
      this.busy.set(false);
    }
  }
}

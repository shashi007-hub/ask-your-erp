import { HttpErrorResponse } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';

import { ApiClient, User } from '../api/api-client';

/** Who is using the app. Visitors become guests by themselves; only the owner logs in (/login). */
@Injectable({ providedIn: 'root' })
export class AuthStore {
  private readonly api = inject(ApiClient);
  private readonly _user = signal<User | null>(null);
  private loading: Promise<User | null> | null = null;

  readonly user = this._user.asReadonly();
  readonly isAdmin = computed(() => this._user()?.is_admin ?? false);

  /** The current user, or a new guest. Null only when the server cannot be used right now. */
  load(): Promise<User | null> {
    this.loading ??= this.enter().then(
      (user) => {
        this._user.set(user);
        return user;
      },
      () => {
        this.loading = null; // the next navigation tries again
        return null;
      },
    );
    return this.loading;
  }

  private async enter(): Promise<User> {
    try {
      return await this.api.me();
    } catch (err) {
      if (err instanceof HttpErrorResponse && err.status === 401) return this.api.enterAsGuest();
      throw err;
    }
  }

  async login(username: string, password: string): Promise<void> {
    const user = await this.api.login(username, password);
    this._user.set(user);
    this.loading = Promise.resolve(user);
  }

  async logout(): Promise<void> {
    try {
      await this.api.logout();
    } catch (err) {
      if (!(err instanceof HttpErrorResponse) || err.status !== 401) throw err;
    }
    this.clear();
  }

  /** Forget the session locally (e.g. after a 401); the next load() starts a new one. */
  clear(): void {
    this._user.set(null);
    this.loading = null;
  }
}

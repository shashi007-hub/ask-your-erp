import { HttpErrorResponse } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';

import { ApiClient, User } from '../api/api-client';

/** The logged-in user. `load()` asks the backend once per app start. */
@Injectable({ providedIn: 'root' })
export class AuthStore {
  private readonly api = inject(ApiClient);
  private readonly _user = signal<User | null>(null);
  private loading: Promise<User | null> | null = null;

  readonly user = this._user.asReadonly();
  readonly isLoggedIn = computed(() => this._user() !== null);

  load(): Promise<User | null> {
    this.loading ??= this.api.me().then(
      (user) => {
        this._user.set(user);
        return user;
      },
      () => null,
    );
    return this.loading;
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

  /** Forget the session locally (e.g. after a 401). */
  clear(): void {
    this._user.set(null);
    this.loading = Promise.resolve(null);
  }
}

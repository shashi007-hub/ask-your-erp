import { TestBed } from '@angular/core/testing';
import { ActivatedRouteSnapshot, Router, RouterStateSnapshot, UrlTree } from '@angular/router';

import { User } from '../api/api-client';
import { authGuard } from './auth.guard';
import { AuthStore } from './auth.store';

function runGuard(user: User | null): Promise<unknown> {
  TestBed.configureTestingModule({
    providers: [{ provide: AuthStore, useValue: { load: () => Promise.resolve(user) } }],
  });
  const state = { url: '/spend' } as RouterStateSnapshot;
  return TestBed.runInInjectionContext(() =>
    authGuard({} as ActivatedRouteSnapshot, state),
  ) as Promise<unknown>;
}

describe('authGuard', () => {
  it('lets a logged-in user through', async () => {
    expect(await runGuard({ id: 'u1', username: 'demo' })).toBe(true);
  });

  it('sends a visitor to /login and remembers where they were going', async () => {
    const result = await runGuard(null);
    expect(result).toBeInstanceOf(UrlTree);
    expect(TestBed.inject(Router).serializeUrl(result as UrlTree)).toBe('/login?next=%2Fspend');
  });
});

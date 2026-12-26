import { HttpErrorResponse } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { ActivatedRouteSnapshot, Router, RouterStateSnapshot, UrlTree } from '@angular/router';

import { ApiClient, User } from '../api/api-client';
import { sessionGuard } from './auth.guard';
import { AuthStore } from './auth.store';

const GUEST: User = { id: 'g1', username: 'guest-1', is_admin: false };
const fail = (status: number) => () => Promise.reject(new HttpErrorResponse({ status }));

function runGuard(api: Partial<ApiClient>): Promise<unknown> {
  TestBed.configureTestingModule({ providers: [{ provide: ApiClient, useValue: api }] });
  const state = { url: '/spend' } as RouterStateSnapshot;
  return TestBed.runInInjectionContext(() =>
    sessionGuard({} as ActivatedRouteSnapshot, state),
  ) as Promise<unknown>;
}

describe('sessionGuard', () => {
  it('turns a new visitor into a guest without a login page', async () => {
    expect(await runGuard({ me: fail(401), enterAsGuest: () => Promise.resolve(GUEST) })).toBe(
      true,
    );
    expect(TestBed.inject(AuthStore).user()).toEqual(GUEST);
    expect(TestBed.inject(AuthStore).isAdmin()).toBe(false);
  });

  it('keeps an existing session', async () => {
    expect(await runGuard({ me: () => Promise.resolve(GUEST), enterAsGuest: fail(500) })).toBe(
      true,
    );
  });

  it('shows /unavailable when no session can be started', async () => {
    const result = await runGuard({ me: fail(401), enterAsGuest: fail(429) });
    expect(result).toBeInstanceOf(UrlTree);
    const url = TestBed.inject(Router).serializeUrl(result as UrlTree);
    expect(url).toBe('/unavailable?next=%2Fspend');
  });
});

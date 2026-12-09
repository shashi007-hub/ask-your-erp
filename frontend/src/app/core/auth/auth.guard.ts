import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';

import { AuthStore } from './auth.store';

// inject() only works before the first `await`, so both guards resolve services up front.

/** Every route except /login: no session -> /login?next=<where you wanted to go>. */
export const authGuard: CanActivateFn = async (_route, state) => {
  const auth = inject(AuthStore);
  const router = inject(Router);
  const user = await auth.load();
  return user ? true : router.createUrlTree(['/login'], { queryParams: { next: state.url } });
};

/** /login itself: already logged in -> home. */
export const guestGuard: CanActivateFn = async () => {
  const auth = inject(AuthStore);
  const router = inject(Router);
  const user = await auth.load();
  return user ? router.createUrlTree(['/']) : true;
};

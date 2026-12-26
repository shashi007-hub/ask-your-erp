import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';

import { AuthStore } from './auth.store';

// inject() only works before the first `await`, so both guards resolve services up front.

/** Every page: make sure there is a session (visitors get a guest one), else /unavailable. */
export const sessionGuard: CanActivateFn = async (_route, state) => {
  const auth = inject(AuthStore);
  const router = inject(Router);
  const user = await auth.load();
  return user ? true : router.createUrlTree(['/unavailable'], { queryParams: { next: state.url } });
};

/** /login is for the owner: already admin -> home. */
export const ownerLoginGuard: CanActivateFn = async () => {
  const auth = inject(AuthStore);
  const router = inject(Router);
  await auth.load();
  return auth.isAdmin() ? router.createUrlTree(['/']) : true;
};

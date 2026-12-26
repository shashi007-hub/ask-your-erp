import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { Router } from '@angular/router';
import { catchError, throwError } from 'rxjs';

import { AuthStore } from './auth.store';

const AUTH_CHECKS = new Set(['/api/auth/login', '/api/auth/me', '/api/auth/guest']);

/** The session ended while the app was open: offer a fresh start (not automatic, so it cannot loop). */
export const unauthorizedInterceptor: HttpInterceptorFn = (req, next) => {
  const auth = inject(AuthStore);
  const router = inject(Router);
  return next(req).pipe(
    catchError((err: unknown) => {
      if (err instanceof HttpErrorResponse && err.status === 401 && !AUTH_CHECKS.has(req.url)) {
        auth.clear();
        void router.navigate(['/unavailable'], { queryParams: { next: router.url } });
      }
      return throwError(() => err);
    }),
  );
};

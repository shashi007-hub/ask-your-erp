import { HttpInterceptorFn } from '@angular/common/http';

const MUTATING = new Set(['POST', 'PUT', 'PATCH', 'DELETE']);

export function readCookie(name: string, cookies: string = document.cookie): string | null {
  for (const part of cookies.split(';')) {
    const [key, ...rest] = part.trim().split('=');
    if (key === name) return decodeURIComponent(rest.join('='));
  }
  return null;
}

/** Double-submit CSRF: copy the csrf_token cookie into X-CSRF-Token on mutating /api calls. */
export const csrfInterceptor: HttpInterceptorFn = (req, next) => {
  const token = readCookie('csrf_token');
  if (!token || !MUTATING.has(req.method) || !req.url.startsWith('/api/')) return next(req);
  return next(req.clone({ setHeaders: { 'X-CSRF-Token': token } }));
};

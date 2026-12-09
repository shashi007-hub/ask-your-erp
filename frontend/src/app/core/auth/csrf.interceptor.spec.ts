import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { csrfInterceptor, readCookie } from './csrf.interceptor';

describe('csrfInterceptor', () => {
  let http: HttpClient;
  let backend: HttpTestingController;

  beforeEach(() => {
    document.cookie = 'csrf_token=tok123; path=/';
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([csrfInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpClient);
    backend = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    document.cookie = 'csrf_token=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/';
  });

  it('adds X-CSRF-Token to mutating /api requests only', () => {
    http.put('/api/usage/budget', {}).subscribe();
    http.get('/api/usage/budget').subscribe();
    expect(backend.expectOne({ method: 'PUT' }).request.headers.get('X-CSRF-Token')).toBe('tok123');
    expect(backend.expectOne({ method: 'GET' }).request.headers.has('X-CSRF-Token')).toBe(false);
  });

  it('reads one cookie out of many', () => {
    expect(readCookie('csrf_token', 'a=1; csrf_token=x%3Dy; b=2')).toBe('x=y');
    expect(readCookie('missing', 'a=1')).toBeNull();
  });
});

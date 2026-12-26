import { Component, inject } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';

import { Button } from '../../ui/button/button';

/** No session: the server is down, too many visits from one network, or the session ended. */
@Component({
  selector: 'app-unavailable-page',
  imports: [Button],
  host: { class: 'grid min-h-full place-items-center px-4' },
  template: `
    <div class="max-w-sm text-center" role="alert">
      <h1 class="text-xl font-semibold">Your session has ended</h1>
      <p class="mt-2 text-sm text-muted">
        Start a new one to continue. If this page comes back, the demo is busy: try again in a few
        minutes.
      </p>
      <button uiButton class="mt-6" type="button" (click)="retry()">Start again</button>
    </div>
  `,
})
export class UnavailablePage {
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);

  protected retry(): void {
    const next = this.route.snapshot.queryParamMap.get('next');
    void this.router.navigateByUrl(next?.startsWith('/') ? next : '/');
  }
}

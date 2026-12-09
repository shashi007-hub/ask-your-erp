import { Component, inject } from '@angular/core';
import { RouterOutlet } from '@angular/router';

import { ThemeStore } from './core/theme/theme.store';
import { ToastHost } from './ui/toast/toast-host';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet, ToastHost],
  host: { class: 'block h-full' },
  template: `<router-outlet /><ui-toast-host />`,
})
export class App {
  // Created at start so the saved / OS theme is applied before first paint of the shell.
  protected readonly theme = inject(ThemeStore);
}

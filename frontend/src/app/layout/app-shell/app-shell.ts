import { Component } from '@angular/core';
import { RouterOutlet } from '@angular/router';

import { Sidebar } from '../sidebar/sidebar';
import { TopBar } from '../top-bar/top-bar';

/** Logged-in layout: sidebar, glass top bar with spend pill, page content. */
@Component({
  selector: 'app-shell',
  imports: [RouterOutlet, Sidebar, TopBar],
  host: { class: 'flex h-full' },
  template: `
    <app-sidebar />
    <div class="flex min-w-0 flex-1 flex-col overflow-y-auto">
      <app-top-bar />
      <main class="mx-auto w-full max-w-6xl flex-1 px-6 py-8">
        <router-outlet />
      </main>
    </div>
  `,
})
export class AppShell {}

import { Component } from '@angular/core';
import { RouterOutlet } from '@angular/router';

import { Sidebar } from '../sidebar/sidebar';
import { TabBar } from '../tab-bar/tab-bar';
import { TopBar } from '../top-bar/top-bar';

/** App layout: sidebar (tab bar on phones), glass top bar with spend pill, page content. */
@Component({
  selector: 'app-shell',
  imports: [RouterOutlet, Sidebar, TabBar, TopBar],
  host: { class: 'flex h-full' },
  template: `
    <app-sidebar />
    <div class="flex min-w-0 flex-1 flex-col">
      <div class="flex min-h-0 flex-1 flex-col overflow-y-auto">
        <app-top-bar />
        <main class="mx-auto w-full max-w-6xl flex-1 px-4 py-6 md:px-6 md:py-8">
          <router-outlet />
        </main>
        <p class="px-4 pb-6 text-[11px] leading-relaxed text-muted md:hidden">
          Questions go to an AI model and are deleted after about a week. Please leave out personal
          data.
        </p>
      </div>
      <app-tab-bar />
    </div>
  `,
})
export class AppShell {}

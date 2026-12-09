import { Routes } from '@angular/router';

import { authGuard, guestGuard } from './core/auth/auth.guard';
import { AppShell } from './layout/app-shell/app-shell';

export const routes: Routes = [
  {
    path: 'login',
    canActivate: [guestGuard],
    title: 'Log in · Ask Your ERP',
    loadComponent: () => import('./features/login/login.page').then((m) => m.LoginPage),
  },
  {
    path: '',
    component: AppShell,
    canActivate: [authGuard],
    children: [
      { path: '', pathMatch: 'full', redirectTo: 'ask' },
      {
        path: 'ask',
        title: 'Ask · Ask Your ERP',
        loadComponent: () => import('./features/ask/ask.page').then((m) => m.AskPage),
      },
      {
        path: 'history',
        title: 'History · Ask Your ERP',
        loadComponent: () => import('./features/history/history.page').then((m) => m.HistoryPage),
      },
      {
        path: 'schema',
        title: 'Schema · Ask Your ERP',
        loadComponent: () => import('./features/schema/schema.page').then((m) => m.SchemaPage),
      },
      {
        path: 'spend',
        title: 'Spend · Ask Your ERP',
        loadComponent: () => import('./features/spend/spend.page').then((m) => m.SpendPage),
      },
    ],
  },
  { path: '**', redirectTo: '' },
];

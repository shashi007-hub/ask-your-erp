import {
  LucideDatabase,
  LucideHistory,
  LucideMessageSquareText,
  LucideWallet,
} from '@lucide/angular';

/** Main pages, shown in the sidebar (desktop) and the tab bar (phones). */
export const NAV = [
  { path: '/ask', label: 'Ask', icon: LucideMessageSquareText },
  { path: '/history', label: 'History', icon: LucideHistory },
  { path: '/schema', label: 'Schema', icon: LucideDatabase },
  { path: '/spend', label: 'Spend', icon: LucideWallet },
];

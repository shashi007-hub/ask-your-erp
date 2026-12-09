/** "/" focuses the page's search box, unless the user is already typing in a field. */
export function focusSearchOnSlash(event: Event, inputId: string): void {
  const target = event.target as HTMLElement | null;
  if (target?.closest('input, textarea, [contenteditable="true"]')) return;
  event.preventDefault();
  document.getElementById(inputId)?.focus();
}

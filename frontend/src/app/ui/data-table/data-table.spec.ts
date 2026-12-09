import { TestBed } from '@angular/core/testing';

import { Column, DataTable } from './data-table';

interface Row {
  name: string;
  cost: number;
}
const COLUMNS: Column<Row>[] = [
  { key: 'name', label: 'Name', value: (r) => r.name },
  { key: 'cost', label: 'Cost', value: (r) => r.cost.toFixed(2), align: 'right' },
];

describe('DataTable', () => {
  async function render(rows: Row[]) {
    const fixture = TestBed.createComponent(DataTable<Row>);
    fixture.componentRef.setInput('columns', COLUMNS);
    fixture.componentRef.setInput('rows', rows);
    fixture.componentRef.setInput('emptyText', 'No calls');
    await fixture.whenStable();
    return fixture.nativeElement as HTMLElement;
  }

  it('renders a header row and one row per item', async () => {
    const el = await render([{ name: 'a', cost: 1.5 }]);
    expect([...el.querySelectorAll('th')].map((th) => th.getAttribute('scope'))).toEqual([
      'col',
      'col',
    ]);
    expect(el.querySelector('tbody td:last-child')?.textContent?.trim()).toBe('1.50');
  });

  it('shows the empty text when there are no rows', async () => {
    const el = await render([]);
    expect(el.querySelector('tbody')?.textContent).toContain('No calls');
  });
});

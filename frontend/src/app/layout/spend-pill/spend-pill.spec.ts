import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { ApiClient, UsageSummary } from '../../core/api/api-client';
import { SpendPill } from './spend-pill';

function summary(usedPct: number, estimatedShare = 0): UsageSummary {
  return {
    total_inr: 1,
    calls: 1,
    estimated_share: estimatedShare,
    budget: { monthly_inr: 100, used_inr: usedPct, used_pct: usedPct, hard_stop: true },
  };
}

async function render(data: UsageSummary): Promise<HTMLElement> {
  TestBed.configureTestingModule({
    providers: [
      provideRouter([]),
      { provide: ApiClient, useValue: { usageSummary: () => Promise.resolve(data) } },
    ],
  });
  const fixture = TestBed.createComponent(SpendPill);
  await fixture.whenStable();
  await fixture.whenStable();
  return fixture.nativeElement.querySelector('[data-testid=spend-pill]');
}

describe('SpendPill', () => {
  it('shows month-to-date spend and budget %', async () => {
    const pill = await render(summary(12.5));
    expect(pill.textContent).toContain('₹12.50');
    expect(pill.textContent).toContain('12.5 %');
    expect(pill.className).not.toContain('text-warning');
  });

  it('turns amber at 80 % and red at 100 %', async () => {
    expect((await render(summary(85))).className).toContain('text-warning');
    TestBed.resetTestingModule();
    expect((await render(summary(100))).className).toContain('text-danger');
  });

  it('marks estimated amounts with ≈', async () => {
    expect((await render(summary(5, 0.5))).textContent).toContain('≈');
  });
});

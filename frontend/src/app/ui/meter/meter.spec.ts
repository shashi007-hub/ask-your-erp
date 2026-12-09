import { TestBed } from '@angular/core/testing';

import { Meter, meterTone } from './meter';

describe('meterTone', () => {
  it('turns amber at 80 % and red at 100 %', () => {
    expect([0, 79.9, 80, 99.9, 100, 150].map(meterTone)).toEqual([
      'ok',
      'ok',
      'warning',
      'warning',
      'danger',
      'danger',
    ]);
  });
});

describe('Meter', () => {
  it('clamps the bar but reports the real tone', async () => {
    const fixture = TestBed.createComponent(Meter);
    fixture.componentRef.setInput('value', 130);
    await fixture.whenStable();
    const bar: HTMLElement = fixture.nativeElement.querySelector('[role=progressbar]');
    expect(bar.getAttribute('aria-valuenow')).toBe('100');
    expect(bar.firstElementChild?.className).toContain('bg-danger');
  });
});

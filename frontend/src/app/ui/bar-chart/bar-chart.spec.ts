import { niceMax, placeBars } from './bar-chart';

describe('niceMax', () => {
  it('rounds up to 1 / 2 / 2.5 / 5 × 10^k, including tiny amounts', () => {
    expect([0.006422, 0.03, 7, 120, 2000].map(niceMax)).toEqual([0.01, 0.05, 10, 200, 2000]);
    expect(niceMax(0)).toBe(1);
  });
});

describe('placeBars', () => {
  it('scales bars against the nice axis maximum and keeps tiny values visible', () => {
    const { bars, ticks } = placeBars(
      [
        { label: 'a', value: 8, hint: '' },
        { label: 'b', value: 0.0001, hint: '' },
        { label: 'c', value: 0, hint: '' },
      ],
      300,
      100,
    );
    expect(bars.map((b) => b.height)).toEqual([80, 2, 0]); // axis top is 10
    expect(ticks.map((t) => t.value)).toEqual([0, 2.5, 5, 7.5, 10]);
  });
});

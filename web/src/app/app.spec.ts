import { describe, expect, it } from 'vitest';
import { scaleSeries, toPath } from './chart';

describe('chart helpers', () => {
  it('maps min to the bottom and max to the top of the padded box', () => {
    const p = scaleSeries([10, 20, 30], 100, 100, 10);
    expect(p[0]).toEqual({ x: 10, y: 90 });
    expect(p[2]).toEqual({ x: 90, y: 10 });
  });
  it('handles empty, single-value and flat series without NaN', () => {
    expect(scaleSeries([], 100, 100)).toEqual([]);
    expect(scaleSeries([5], 100, 100).every(p => Number.isFinite(p.x) && Number.isFinite(p.y))).toBe(true);
    expect(scaleSeries([3, 3, 3], 100, 100).every(p => Number.isFinite(p.y))).toBe(true);
  });
  it('builds an SVG path', () => {
    expect(toPath([{ x: 1, y: 2 }, { x: 3, y: 4 }])).toBe('M1.0,2.0 L3.0,4.0');
  });
});

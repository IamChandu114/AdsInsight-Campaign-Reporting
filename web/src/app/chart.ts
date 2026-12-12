export interface Point { x: number; y: number; }

/** Maps values to SVG coordinates inside a w x h box with padding. Pure function: unit-tested. */
export function scaleSeries(values: number[], w: number, h: number, pad = 24): Point[] {
  if (values.length === 0) return [];
  const min = Math.min(...values), max = Math.max(...values);
  const span = max - min || 1;
  const step = values.length > 1 ? (w - 2 * pad) / (values.length - 1) : 0;
  return values.map((v, i) => ({ x: pad + i * step, y: h - pad - ((v - min) / span) * (h - 2 * pad) }));
}

export function toPath(points: Point[]): string {
  return points.map((p, i) => `${i === 0 ? 'M' : 'L'}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' ');
}

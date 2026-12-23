import { describe, expect, it } from 'vitest';
import { edgeCurve, pointAt, tangentAt, trimEnd, truckPosition, legsToCurves } from './geometry';
describe('Restored map geometry', () => {
  it('keeps curve endpoints and the midpoint of a straight route', () => {
    const curve = edgeCurve({ x: 0, y: 0 }, { x: 200, y: 0 });
    expect(pointAt(curve, 0)).toEqual({ x: 0, y: 0 }); expect(pointAt(curve, 1)).toEqual({ x: 200, y: 0 });
    expect(pointAt(curve, .5)).toEqual({ x: 100, y: 0 }); expect(tangentAt(curve, .5).y).toBe(0);
  });
  it('puts opposite directed edges on different sides', () => {
    const a = { x: 0, y: 0 }, b = { x: 200, y: 0 };
    expect(edgeCurve(a, b, 32).c.y).toBe(32); expect(edgeCurve(b, a, 32).c.y).toBe(-32);
  });
  it('trims an arrow at the target node boundary', () => {
    const c = edgeCurve({ x: 0, y: 0 }, { x: 200, y: 0 });
    expect(pointAt(c, trimEnd(c, 40)).x).toBeCloseTo(160);
  });
  it('moves a truck through multiple legs by time and stops at destination', () => {
    const legs = [{ curve: edgeCurve({ x: 0, y: 0 }, { x: 100, y: 0 }), minutes: 10 }, { curve: edgeCurve({ x: 100, y: 0 }, { x: 100, y: 100 }), minutes: 20 }];
    expect(truckPosition(legs, 20)?.pos).toEqual({ x: 100, y: 50 });
    expect(truckPosition(legs, 50)?.pos).toEqual({ x: 100, y: 100 }); expect(truckPosition([], 1)).toBeNull();
  });
  it('does not draw a shipment when a network endpoint is missing', () => {
    expect(legsToCurves([{ from: { type: 'warehouse', id: 1, name: 'A' }, to: { type: 'pickupPoint', id: 2, name: 'B' }, minutes: 10 }], () => undefined, () => false)).toBeNull();
  });
});

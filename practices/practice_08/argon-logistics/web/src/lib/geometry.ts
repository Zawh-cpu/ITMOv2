import { nodeKey, type NodeKey, type PlanLeg } from './types';
export type Pt = { x: number; y: number };
export type Curve = { p0: Pt; c: Pt; p1: Pt };
export const NODE_RADIUS = 32;
export const OPPOSITE_BEND = 32;
const clamp = (n: number) => Math.max(0, Math.min(1, n));
export function edgeCurve(p0: Pt, p1: Pt, bend = 0): Curve {
  const dx = p1.x - p0.x, dy = p1.y - p0.y, len = Math.hypot(dx, dy) || 1;
  return { p0, p1, c: { x: (p0.x + p1.x) / 2 - dy / len * bend, y: (p0.y + p1.y) / 2 + dx / len * bend } };
}
export function pointAt(curve: Curve, t: number): Pt {
  t = clamp(t); const u = 1 - t;
  return { x: u * u * curve.p0.x + 2 * u * t * curve.c.x + t * t * curve.p1.x, y: u * u * curve.p0.y + 2 * u * t * curve.c.y + t * t * curve.p1.y };
}
export function tangentAt(curve: Curve, t: number): Pt {
  t = clamp(t);
  return { x: 2 * (1 - t) * (curve.c.x - curve.p0.x) + 2 * t * (curve.p1.x - curve.c.x), y: 2 * (1 - t) * (curve.c.y - curve.p0.y) + 2 * t * (curve.p1.y - curve.c.y) };
}
export function trimEnd(curve: Curve, radius: number): number {
  let low = 0, high = 1;
  for (let i = 0; i < 32; i++) {
    const mid = (low + high) / 2, p = pointAt(curve, mid);
    if (Math.hypot(p.x - curve.p1.x, p.y - curve.p1.y) > radius) low = mid; else high = mid;
  }
  return (low + high) / 2;
}
type TimedCurve = { curve: Curve; minutes: number };
export function legsToCurves(legs: PlanLeg[], position: (key: NodeKey) => Pt | undefined, opposite: (from: NodeKey, to: NodeKey) => boolean): TimedCurve[] | null {
  const result: TimedCurve[] = [];
  for (const leg of legs) {
    const a = nodeKey(leg.from.type, leg.from.id), b = nodeKey(leg.to.type, leg.to.id);
    const p0 = position(a), p1 = position(b);
    if (!p0 || !p1) return null;
    result.push({ curve: edgeCurve(p0, p1, opposite(a, b) ? OPPOSITE_BEND : 0), minutes: leg.minutes });
  }
  return result;
}
export function truckPosition(legs: TimedCurve[], elapsed: number): { pos: Pt; angle: number } | null {
  if (!legs.length) return null;
  let remaining = Math.max(0, elapsed);
  for (let i = 0; i < legs.length; i++) {
    const { curve, minutes } = legs[i];
    if (remaining <= minutes || i === legs.length - 1) {
      const t = minutes > 0 ? clamp(remaining / minutes) : 1, tangent = tangentAt(curve, t);
      return { pos: pointAt(curve, t), angle: Math.atan2(tangent.y, tangent.x) };
    }
    remaining -= minutes;
  }
  return null;
}

import * as turf from '@turf/turf';
import type { Feature, Polygon, LineString } from 'geojson';

export type Pos = [number, number];
export interface Way { nodes: number[]; coords: Pos[]; oneway: 0 | 1 | -1 }
export interface Zone { severity: string; geometry: Polygon }
export interface Report { status: string; geometry: LineString }
interface Edge { to: number; cost: number; risky: boolean }

// Critical is very costly but not removed, so people inside a zone can still get out.
const PENALTY: Record<string, number> = { low: 1.5, medium: 3, high: 10, critical: 100 };
const meters = (a: Pos, b: Pos) => turf.distance(a, b, { units: 'meters' });

export function buildGraph(ways: Way[], zones: Zone[], reports: Report[]) {
  const pos = new Map<number, Pos>();
  const edges = new Map<number, Edge[]>();
  const polys: Feature<Polygon>[] = zones.map((z) => turf.feature(z.geometry));

  const add = (from: number, to: number, cost: number, risky: boolean) => {
    if (!edges.has(from)) edges.set(from, []);
    edges.get(from)!.push({ to, cost, risky });
  };
  for (const way of ways) {
    for (let i = 1; i < way.nodes.length; i++) {
      const [u, v] = [way.nodes[i - 1], way.nodes[i]];
      const [a, b] = [way.coords[i - 1], way.coords[i]];
      const segment = turf.lineString([a, b]);
      const mid = turf.midpoint(a, b);
      const near = reports.filter((r) => turf.pointToLineDistance(mid, turf.feature(r.geometry), { units: 'meters' }) < 20);
      if (near.some((r) => r.status === 'blocked')) continue;

      let factor = near.some((r) => r.status === 'restricted') ? 3 : 1;
      let risky = factor > 1;
      zones.forEach((z, k) => {
        if (turf.booleanIntersects(segment, polys[k])) {
          factor = Math.max(factor, PENALTY[z.severity] ?? 1);
          risky = true;
        }
      });
      pos.set(u, a);
      pos.set(v, b);
      const cost = meters(a, b) * factor;
      if (way.oneway >= 0) add(u, v, cost, risky);
      if (way.oneway <= 0) add(v, u, cost, risky);
    }
  }
  return { pos, edges };
}

class MinHeap {
  private a: [number, number][] = [];
  push(item: [number, number]) {
    let i = this.a.push(item) - 1;
    while (i > 0) {
      const p = (i - 1) >> 1;
      if (this.a[p][0] <= item[0]) break;
      this.a[i] = this.a[p];
      i = p;
    }
    this.a[i] = item;
  }
  pop() {
    const top = this.a[0];
    const last = this.a.pop();
    if (this.a.length && last) {
      let i = 0;
      for (let c = 1; c < this.a.length; c = 2 * i + 1) {
        if (c + 1 < this.a.length && this.a[c + 1][0] < this.a[c][0]) c++;
        if (this.a[c][0] >= last[0]) break;
        this.a[i] = this.a[c];
        i = c;
      }
      this.a[i] = last;
    }
    return top;
  }
}

export function safeRoute(graph: ReturnType<typeof buildGraph>, start: Pos, end: Pos) {
  const nearest = (p: Pos) => {
    let best: number | null = null;
    let bestD = 500; // meters
    for (const [id, c] of graph.pos) {
      const d = meters(p, c);
      if (d < bestD) [best, bestD] = [id, d];
    }
    return best;
  };
  const s = nearest(start);
  const t = nearest(end);
  if (s === null || t === null) return null;

  const h = (n: number) => meters(graph.pos.get(n)!, graph.pos.get(t)!);
  const cost = new Map([[s, 0]]);
  const prev = new Map<number, { from: number; risky: boolean }>();
  const done = new Set<number>();
  const open = new MinHeap();
  open.push([h(s), s]);

  for (let item = open.pop(); item; item = open.pop()) {
    const n = item[1];
    if (n === t) {
      const coords: Pos[] = [graph.pos.get(t)!];
      let crossesRisk = false;
      for (let c = t; c !== s; c = prev.get(c)!.from) {
        crossesRisk ||= prev.get(c)!.risky;
        coords.push(graph.pos.get(prev.get(c)!.from)!);
      }
      coords.reverse();
      const distanceMeters = coords.slice(1).reduce((sum, c, i) => sum + meters(coords[i], c), 0);
      return { geometry: { type: 'LineString' as const, coordinates: coords }, distanceMeters, crossesRisk };
    }
    if (done.has(n)) continue;
    done.add(n);
    for (const e of graph.edges.get(n) ?? []) {
      const next = cost.get(n)! + e.cost;
      if (next < (cost.get(e.to) ?? Infinity)) {
        cost.set(e.to, next);
        prev.set(e.to, { from: n, risky: e.risky });
        open.push([next + h(e.to), e.to]);
      }
    }
  }
  return null;
}

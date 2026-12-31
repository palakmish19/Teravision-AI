import { test } from 'node:test';
import assert from 'node:assert';
import { buildGraph, safeRoute, Way, Zone } from './astar';

const ways: Way[] = [
  { nodes: [1, 2, 3], coords: [[77.2, 28.6], [77.205, 28.6], [77.21, 28.6]], oneway: 0 },
  { nodes: [1, 4, 3], coords: [[77.2, 28.6], [77.205, 28.604], [77.21, 28.6]], oneway: 0 },
];
const flood: Zone = { severity: 'high', geometry: { type: 'Polygon', coordinates: [[[77.204, 28.599], [77.206, 28.599], [77.206, 28.601], [77.204, 28.601], [77.204, 28.599]]] } };

test('takes the short road when safe', () => {
  const r = safeRoute(buildGraph(ways, [], []), [77.2, 28.6], [77.21, 28.6]);
  assert.strictEqual(r?.geometry.coordinates[1][1], 28.6);
});
test('goes around a flood', () => {
  const r = safeRoute(buildGraph(ways, [flood], []), [77.2, 28.6], [77.21, 28.6]);
  assert.strictEqual(r?.geometry.coordinates[1][1], 28.604);
  assert.strictEqual(r?.crossesRisk, false);
});

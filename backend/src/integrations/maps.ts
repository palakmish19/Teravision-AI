import type { Pos, Way } from '../utils/astar';

const headers = { 'User-Agent': 'TerraVisionAI-student-project' };

export async function fetchRoads([w, s, e, n]: number[]): Promise<Way[]> {
  const query = `[out:json][timeout:25];way[highway~"^(motorway|trunk|primary|secondary|tertiary|unclassified|residential|living_street|service)(_link)?$"](${s},${w},${n},${e});out geom;`;
  const res = await fetch('https://overpass-api.de/api/interpreter', {
    method: 'POST', headers, body: new URLSearchParams({ data: query }), signal: AbortSignal.timeout(30000),
  });
  if (!res.ok) throw Object.assign(new Error('Road data service failed'), { status: 502 });
  const data = (await res.json()) as { elements: { nodes: number[]; geometry: { lat: number; lon: number }[]; tags: Record<string, string> }[] };
  return data.elements.map((el) => ({
    nodes: el.nodes,
    coords: el.geometry.map((p): Pos => [p.lon, p.lat]),
    oneway: el.tags.oneway === '-1' ? -1 : el.tags.oneway === 'yes' || el.tags.junction === 'roundabout' ? 1 : 0,
  }));
}

// Public demo server, for development only.
export async function baselineRoute(start: Pos, end: Pos) {
  try {
    const url = `https://router.project-osrm.org/route/v1/driving/${start.join(',')};${end.join(',')}?overview=full&geometries=geojson`;
    const res = await fetch(url, { headers, signal: AbortSignal.timeout(10000) });
    const data = (await res.json()) as { routes?: { geometry: unknown; distance: number }[] };
    const r = data.routes?.[0];
    return r ? { geometry: r.geometry, distanceMeters: r.distance } : null;
  } catch {
    return null;
  }
}

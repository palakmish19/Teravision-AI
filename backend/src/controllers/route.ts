import { RequestHandler } from 'express';
import * as turf from '@turf/turf';
import { z } from 'zod';
import { RiskZone, RoadReport, Shelter } from '../models';
import { position } from '../utils/schemas';
import { buildGraph, safeRoute, Pos, Zone, Report } from '../utils/astar';
import { fetchRoads, baselineRoute } from '../integrations/maps';

const body = z.object({ start: position, end: position.optional() });

export const findSafeRoute: RequestHandler = async (req, res) => {
  const { start, end: wanted } = body.parse(req.body);
  let end: Pos | undefined = wanted;
  let shelter = null;
  if (!end) {
    shelter = await Shelter.findOne({
      location: { $near: { $geometry: { type: 'Point', coordinates: start }, $maxDistance: 10000 } },
      $expr: { $lt: ['$occupancy', '$capacity'] },
    });
    if (!shelter) return void res.status(404).json({ error: 'No shelter with space within 10 km' });
    end = (shelter.location as unknown as { coordinates: Pos }).coordinates;
  }
  if (turf.distance(start, end) > 10) return void res.status(400).json({ error: 'Points must be within 10 km' });

  const [w, s, e, n] = turf.bbox(turf.lineString([start, end]));
  const box = [w - 0.01, s - 0.01, e + 0.01, n + 0.01];
  const area = { $geoIntersects: { $geometry: turf.bboxPolygon(box as [number, number, number, number]).geometry } };
  const [ways, zones, reports] = await Promise.all([
    fetchRoads(box),
    RiskZone.find({ geometry: area }).lean(),
    RoadReport.find({ geometry: area }).lean(),
  ]);
  const safe = safeRoute(buildGraph(ways, zones as unknown as Zone[], reports as unknown as Report[]), start, end);
  if (!safe) return void res.status(404).json({ error: 'No road route found' });
  res.json({ safe, baseline: await baselineRoute(start, end), shelter });
};

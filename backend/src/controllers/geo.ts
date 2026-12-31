import { RequestHandler } from 'express';
import { z } from 'zod';
import { Shelter, RiskZone } from '../models';
import { line } from '../utils/schemas';

export const nearbyShelters: RequestHandler = async (req, res) => {
  const q = z.object({ lng: z.coerce.number().min(-180).max(180), lat: z.coerce.number().min(-90).max(90), maxMeters: z.coerce.number().positive().default(10000) }).parse(req.query);
  const shelters = await Shelter.find({
    location: { $near: { $geometry: { type: 'Point', coordinates: [q.lng, q.lat] }, $maxDistance: q.maxMeters } },
    $expr: { $lt: ['$occupancy', '$capacity'] },
  }).limit(10);
  res.json(shelters);
};
export const risksOnRoute: RequestHandler = async (req, res) => {
  const route = line.parse(req.body);
  res.json(await RiskZone.find({ geometry: { $geoIntersects: { $geometry: route } } }));
};

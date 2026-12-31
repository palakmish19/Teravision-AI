import { Router, RequestHandler } from 'express';
import { Model } from 'mongoose';
import { ZodTypeAny } from 'zod';
import { Alert, RiskZone, RoadReport, Shelter } from '../models';
import { requireAuth, requireAdmin } from '../middleware/auth';
import * as auth from '../controllers/auth';
import { nearbyShelters, risksOnRoute } from '../controllers/geo';
import { receivePredictions } from '../integrations/ai';
import { findSafeRoute } from '../controllers/route';
import * as s from '../utils/schemas';

export const api = Router();
api.post('/auth/register', auth.register);
api.post('/auth/login', auth.login);
api.get('/shelters/nearby', nearbyShelters);
api.post('/risk-zones/intersecting', risksOnRoute);
api.post('/routes/safe', findSafeRoute);
api.post('/ai/predictions', receivePredictions);

function resource(path: string, Item: Model<any>, schema: ZodTypeAny, writers: RequestHandler[]) {
  api.get(path, async (_req, res) => { res.json(await Item.find().sort({ createdAt: -1 }).limit(200)); });
  api.post(path, ...writers, async (req, res) => {
    const data = schema.parse(req.body);
    res.status(201).json(await Item.create({ ...data, reportedBy: res.locals.user.id }));
  });
  api.delete(`${path}/:id`, requireAuth, requireAdmin, async (req, res) => {
    const found = await Item.findByIdAndDelete(req.params.id);
    res.status(found ? 204 : 404).end();
  });
}
const admin = [requireAuth, requireAdmin];
resource('/shelters', Shelter, s.shelter, admin);
resource('/risk-zones', RiskZone, s.riskZone, admin);
resource('/alerts', Alert, s.alert, admin);
resource('/road-reports', RoadReport, s.roadReport, [requireAuth]);

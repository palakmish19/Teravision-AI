import { RequestHandler } from 'express';
import { z } from 'zod';
import { env } from '../config/env';
import { RiskZone } from '../models';
import { riskZone } from '../utils/schemas';

// Provisional format: confirm it with the AI developer.
const payload = z.object({ predictions: z.array(riskZone).min(1).max(500) });

export const receivePredictions: RequestHandler = async (req, res) => {
  if (req.headers['x-api-key'] !== env.aiApiKey) return void res.status(401).json({ error: 'Bad API key' });
  const { predictions } = payload.parse(req.body);
  const saved = await RiskZone.insertMany(predictions.map((p) => ({ ...p, source: 'ai' })));
  res.status(201).json({ saved: saved.length });
};

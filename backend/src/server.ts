import express, { ErrorRequestHandler } from 'express';
import cors from 'cors';
import mongoose from 'mongoose';
import { ZodError } from 'zod';
import { env } from './config/env';
import { api } from './routes';

const app = express();
app.use(cors({ origin: env.clientUrl }));
app.use(express.json({ limit: '2mb' }));
app.get('/health', (_req, res) => { res.json({ ok: true }); });
app.use('/api', api);

const onError: ErrorRequestHandler = (err, _req, res, _next) => {
  if (err instanceof ZodError) return void res.status(400).json({ error: err.issues });
  if (err.code === 11000) return void res.status(409).json({ error: 'Already exists' });
  if (err.name === 'CastError' || err.name === 'ValidationError') return void res.status(400).json({ error: err.message });
  console.error(err);
  res.status(err.status ?? 500).json({ error: 'Request failed' });
};
app.use(onError);

mongoose.connect(env.mongoUri)
  .then(() => app.listen(env.port, () => console.log(`API on port ${env.port}`)))
  .catch((err) => { console.error(err); process.exit(1); });

import { RequestHandler } from 'express';
import jwt from 'jsonwebtoken';
import { env } from '../config/env';

export const requireAuth: RequestHandler = (req, res, next) => {
  const token = req.headers.authorization?.replace('Bearer ', '');
  try {
    res.locals.user = jwt.verify(token ?? '', env.jwtSecret);
    next();
  } catch {
    res.status(401).json({ error: 'Login required' });
  }
};
export const requireAdmin: RequestHandler = (_req, res, next) => {
  if (res.locals.user?.role !== 'admin') return void res.status(403).json({ error: 'Admin only' });
  next();
};

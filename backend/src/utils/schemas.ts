import { z } from 'zod';
export const position = z.tuple([z.number().min(-180).max(180), z.number().min(-90).max(90)]);
export const point = z.object({ type: z.literal('Point'), coordinates: position });
export const line = z.object({ type: z.literal('LineString'), coordinates: z.array(position).min(2) });
export const polygon = z.object({ type: z.literal('Polygon'), coordinates: z.array(z.array(position).min(4)).min(1) });
export const severity = z.enum(['low', 'medium', 'high', 'critical']);

export const shelter = z.object({ name: z.string().min(1), location: point, capacity: z.number().int().min(0), occupancy: z.number().int().min(0).optional(), contact: z.string().optional() });
export const roadReport = z.object({ geometry: line, status: z.enum(['open', 'restricted', 'blocked']), description: z.string().max(500).optional() });
export const riskZone = z.object({ hazard: z.enum(['flood', 'landslide']), severity, confidence: z.number().min(0).max(1).optional(), geometry: polygon });
export const alert = z.object({ title: z.string().min(1), message: z.string().min(1), severity, location: point });
export const register = z.object({ name: z.string().min(1), email: z.string().email(), password: z.string().min(8) });
export const login = register.pick({ email: true, password: true });

import { Schema, model } from 'mongoose';

const geo = (type: 'Point' | 'LineString' | 'Polygon') => ({
  type: { type: String, enum: [type], required: true },
  coordinates: { type: Schema.Types.Mixed, required: true }, // [longitude, latitude]
});
const severity = { type: String, enum: ['low', 'medium', 'high', 'critical'], required: true };

const userSchema = new Schema({
  name: { type: String, required: true },
  email: { type: String, required: true, unique: true, lowercase: true },
  passwordHash: { type: String, required: true, select: false },
  role: { type: String, enum: ['citizen', 'admin'], default: 'citizen' },
}, { timestamps: true });

const shelterSchema = new Schema({
  name: { type: String, required: true },
  location: geo('Point'),
  capacity: { type: Number, required: true, min: 0 },
  occupancy: { type: Number, default: 0, min: 0 },
  contact: String,
}, { timestamps: true });
shelterSchema.index({ location: '2dsphere' });

const roadReportSchema = new Schema({
  geometry: geo('LineString'),
  status: { type: String, enum: ['open', 'restricted', 'blocked'], required: true },
  description: String,
  reportedBy: { type: Schema.Types.ObjectId, ref: 'User' },
}, { timestamps: true });
roadReportSchema.index({ geometry: '2dsphere' });

const riskZoneSchema = new Schema({
  hazard: { type: String, enum: ['flood', 'landslide'], required: true },
  severity,
  confidence: { type: Number, min: 0, max: 1 },
  geometry: geo('Polygon'),
  source: { type: String, default: 'manual' },
}, { timestamps: true });
riskZoneSchema.index({ geometry: '2dsphere' });

const alertSchema = new Schema({
  title: { type: String, required: true },
  message: { type: String, required: true },
  severity,
  location: geo('Point'),
}, { timestamps: true });
alertSchema.index({ location: '2dsphere' });

export const User = model('User', userSchema);
export const Shelter = model('Shelter', shelterSchema);
export const RoadReport = model('RoadReport', roadReportSchema);
export const RiskZone = model('RiskZone', riskZoneSchema);
export const Alert = model('Alert', alertSchema);

import type { LineString, Point, Polygon } from 'geojson';
export type Severity = 'low' | 'medium' | 'high' | 'critical';
export interface Shelter { _id: string; name: string; location: Point; capacity: number; occupancy: number }
export interface RiskZone { _id: string; hazard: 'flood' | 'landslide'; severity: Severity; geometry: Polygon }
export interface RoadReport { _id: string; status: 'open' | 'restricted' | 'blocked'; geometry: LineString }
export interface Alert { _id: string; title: string; message: string; severity: Severity }
export interface Path { geometry: LineString; distanceMeters: number; crossesRisk?: boolean }
export interface RouteResult { safe: Path; baseline: Path | null; shelter: Shelter | null }

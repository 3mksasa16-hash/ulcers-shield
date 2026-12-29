import type { AlertItem, LatestTelemetry, PressureReading } from '../types';

export type Freshness = { state: 'ONLINE' | 'STALE' | 'OFFLINE'; live: boolean; ageMs: number | null; reason: string };
export function freshness(snapshot: LatestTelemetry | null, elapsedMs: number, failed: boolean,
  staleMs = 15000, offlineMs = 60000): Freshness {
  const ageMs = snapshot?.freshnessKnown === true && typeof snapshot.receiptAgeSeconds === 'number'
    && Number.isFinite(snapshot.receiptAgeSeconds) && snapshot.receiptAgeSeconds >= 0
    && snapshot.receivedAt && Number.isFinite(Date.parse(snapshot.receivedAt))
    ? snapshot.receiptAgeSeconds * 1000 + Math.max(0, elapsedMs) : null;
  if (failed) return { state: 'OFFLINE', live: false, ageMs, reason: 'Monitoring endpoint failed; retained values are last known' };
  if (ageMs === null) return { state: 'OFFLINE', live: false, ageMs, reason: 'No verified packet receipt time; retained values are historical' };
  if (ageMs >= offlineMs) return { state: 'OFFLINE', live: false, ageMs, reason: 'No recent packet reception' };
  if (ageMs >= staleMs) return { state: 'STALE', live: false, ageMs, reason: 'Packets have stopped; last known values only' };
  return { state: 'ONLINE', live: true, ageMs, reason: 'Recent backend packet receipt; physical operation is unverified' };
}

export function pressureAlertLevel(alert: AlertItem): string {
  if (alert.type !== 'pressure' || alert.status !== 'active') return '';
  const level = alert.context?.riskLevel;
  if (level === 'HIGH' || level === 'EMERGENCY') return level;
  // Legacy v1 pressure alerts used warning/critical; system faults are separate.
  return alert.severity === 'critical' ? 'EMERGENCY' : alert.severity === 'warning' ? 'HIGH' : alert.severity.toUpperCase();
}

export function pressureTrend(history: PressureReading[]) {
  const frames = new Map<string, Record<string, string | number | null>>();
  for (const r of history.slice().reverse()) {
    if (!r.timestamp || !['P1', 'P2', 'P3', 'P4'].includes(r.sensorId)) continue;
    const key = `${r.source}:${r.timestamp}:${r.sequenceNumber ?? ''}`;
    const frame = frames.get(key) ?? { timestamp: new Date(r.timestamp).toLocaleTimeString() };
    frame[r.sensorId] = r.status !== 'fault' && typeof r.value === 'number' && Number.isFinite(r.value) ? r.value : null;
    frames.set(key, frame);
  }
  return [...frames.values()];
}

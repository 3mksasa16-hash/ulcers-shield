import type { AlertItem, DeviceSummary, LatestTelemetry, MLPrediction, MLStatus, PressureReading, RiskHistoryPoint, RiskLatest } from './types';

export const API_BASE = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000/api/v1';

export class ApiClient {
  async request<T>(path: string, options: RequestInit = {}): Promise<T> {
    const base = new URL(API_BASE);
    if (!['http:', 'https:'].includes(base.protocol) || base.username || base.password) throw new Error('API URL must be HTTP(S), without embedded credentials');
    if (window.location.protocol === 'https:' && base.protocol !== 'https:') throw new Error('An HTTPS dashboard requires an HTTPS API');
    const headers = new Headers(options.headers);
    headers.set('Content-Type', 'application/json');
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 5000);
    try {
      const response = await fetch(`${API_BASE}${path}`, { ...options, headers, signal: controller.signal });
      if (!response.ok) throw new Error(`Monitoring request failed (${response.status})`);
      return await response.json() as T;
    } finally { window.clearTimeout(timer); }
  }

  devices() { return this.request<DeviceSummary[]>('/devices'); }
  latestTelemetry(deviceId: string) {
    return this.request<LatestTelemetry>(`/devices/${deviceId}/telemetry/latest`);
  }
  telemetryHistory(deviceId: string) { return this.request<PressureReading[]>(`/devices/${deviceId}/telemetry?limit=200`); }
  latestRisk(deviceId: string) { return this.request<RiskLatest>(`/devices/${deviceId}/risk/latest`); }
  riskHistory(deviceId: string) { return this.request<RiskHistoryPoint[]>(`/devices/${deviceId}/risk/history?limit=200`); }
  mlStatus() { return this.request<MLStatus>('/ml/status'); }
  latestMlPrediction(deviceId: string) { return this.request<MLPrediction>(`/ml/devices/${deviceId}/latest`); }
  alerts() { return this.request<AlertItem[]>('/alerts'); }
  reports() { return this.request<any[]>('/reports'); }
  createReport(deviceId: string) { return this.request<any>('/reports', { method: 'POST', body: JSON.stringify({ device_id: deviceId }) }); }
  simulate(options: { scenario?: string; highPressure?: boolean; highTemperature?: boolean; deviceId?: string } = {}) {
    return this.request<any>('/simulation/telemetry', {
      method: 'POST',
      body: JSON.stringify({
        scenario: options.scenario ?? null,
        high_pressure: options.highPressure ?? false,
        high_temperature: options.highTemperature ?? false,
        samples: 12,
        device_id: options.deviceId ?? 'pico2w-01',
      }),
    });
  }
}

export const api = new ApiClient();

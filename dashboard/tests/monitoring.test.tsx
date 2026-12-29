import { act, fireEvent, render, screen, within } from '@testing-library/react';
import { describe, expect, it, vi, afterEach } from 'vitest';
import { PhysicalPressureMap } from '../src/components/pressure/PhysicalPressureMap';
import { AIAdvisory } from '../src/components/AIAdvisory';
import { AlertsPanel } from '../src/components/alerts/AlertsPanel';
import { freshness, pressureTrend } from '../src/services/monitoring';
import { AlertSound } from '../src/services/alertSound';
import { api } from '../src/api';
import { DashboardPage } from '../src/pages/DashboardPage';
import type { AlertItem, LatestTelemetry, MLStatus, PressureReading } from '../src/types';

vi.mock('../src/components/charts/HistoryChart', () => ({ HistoryChart: ({ title }: { title: string }) => <section>{title}</section> }));
afterEach(() => { vi.restoreAllMocks(); vi.useRealTimers(); window.localStorage.clear(); });

// Explicit software SIMULATION fixtures, not Pico W/Velostat measurements or ML data.
function readings(values = [.1, .3, .5, .9]): PressureReading[] {
  return (['upper_left', 'upper_right', 'lower_left', 'lower_right'] as const).map((zone, i) => ({ sensorId: `P${i + 1}`, zone, value: values[i], source: 'simulation',
    timestamp: '2026-10-07T10:00:00Z', status: 'normal' }));
}
function snapshot(age = 0, level: 'HIGH' | 'EMERGENCY' = 'HIGH'): LatestTelemetry {
  return { deviceId: 'pico2w-01', timestamp: '2026-10-07T10:00:00Z', receivedAt: '2026-10-07T10:00:00Z',
    freshnessKnown: true, receiptAgeSeconds: age, sequenceNumber: 1, source: 'simulation',
    deviceSource: 'simulation', hardwareBoard: 'Software simulation', readings: readings(),
    risk: { deviceId: 'pico2w-01', timestamp: '2026-10-07T10:00:00Z', riskLevel: level, overallRiskScore: .7 } };
}
const incompatible: MLStatus = { status: 'incompatible', modelPath: 'historical', datasetPath: 'historical', safetyNote: '', retrainingRequired: true };
const alert: AlertItem = { id: 'SOFTWARE-ALERT', device_id: 'SOFTWARE-DEVICE', type: 'pressure', severity: 'critical',
  status: 'active', title: 'Emergency prototype condition', message: 'Simulation only', created_at: '2026-10-07T10:00:00Z', context: { riskLevel: 'EMERGENCY', source: 'simulation' } };

describe('four physical pressure zones', () => {
  it('shows only P1?P4 sensor readings and current severity', () => {
    render(<PhysicalPressureMap readings={readings()} riskLevel="HIGH" live />);
    expect(screen.getByLabelText('4-Zone Physical Pressure Map')).toBeTruthy();
    for (const label of ['Lower Back', 'Hip Region', 'Tailbone / Sacrum', 'Upper Thighs']) expect(screen.getByText(label)).toBeTruthy();
    expect(screen.getAllByText('HIGH')).toHaveLength(4);
    expect(screen.getByTestId('physical-P1').textContent).toContain('0.10');
    expect(screen.queryByLabelText(/resolution/i)).toBeNull();
  });
  it('shows faulted physical reading as unavailable, never zero', () => {
    const input = readings(); input[0].status = 'fault'; input[0].value = null;
    render(<PhysicalPressureMap readings={input} />);
    expect(screen.getByTestId('physical-P1').textContent).toContain('Unavailable');
    expect(screen.getAllByTestId(/^physical-P/)).toHaveLength(4);
  });
});

describe('provenance and freshness', () => {
  it('AI refuses historical pressure class and confidence even if sent by an endpoint', () => {
    render(<AIAdvisory status={incompatible} prediction={{ status: 'available', riskLevel: 'EMERGENCY', confidence: .99 }} />);
    const panel = screen.getByLabelText('AI Advisory Pressure-Risk Classification');
    expect(panel.textContent).toContain('Unavailable');
    expect(panel.textContent).toContain('zero eligible');
    expect(panel.textContent).not.toContain('99%');
    expect(within(panel).queryByText('EMERGENCY')).toBeNull();
  });
  it('shows a current Pico prediction and its probabilities from telemetry', () => {
    render(<AIAdvisory status={incompatible} onDevicePrediction={{
      modelVersion: 'groningen-rf-test', featureVersion: 'features.v3.1.edge-immobility',
      riskClass: 'MEDIUM', confidence: .7,
      probabilities: { LOW: .1, MEDIUM: .7, HIGH: .15, EMERGENCY: .05 },
    }} />);
    const panel = screen.getByLabelText('AI Advisory Pressure-Risk Classification');
    expect(panel.textContent).toContain('Live · Pico 2 W');
    expect(panel.textContent).toContain('MEDIUM');
    expect(panel.textContent).toContain('70.0%');
    expect(panel.textContent).toContain('features.v3.1.edge-immobility');
  });
  it('ages by backend receipt plus monotonic elapsed time, not future device clock', () => {
    const value = snapshot(2); value.timestamp = '2099-01-01T00:00:00Z';
    expect(freshness(value, 0, false).state).toBe('ONLINE');
    expect(freshness(value, 13000, false).state).toBe('STALE');
    expect(freshness(value, 58000, false).state).toBe('OFFLINE');
    expect(freshness(value, 0, true).live).toBe(false);
  });
  it('missing or unknown receipt metadata is never live', () => {
    const value = snapshot(); value.freshnessKnown = false;
    expect(freshness(value, 0, false).state).toBe('OFFLINE');
    expect(freshness(null, 0, false).live).toBe(false);
  });
  it('preserves four separate pressure trend series and null fault context', () => {
    const input = readings(); input[0].status = 'fault';
    const trend = pressureTrend(input);
    expect(trend).toHaveLength(1);
    expect(trend[0]).toMatchObject({ P1: null, P2: .3, P3: .5, P4: .9 });
  });
  it('collapses alerts while retaining an active emergency indication', () => {
    render(<AlertsPanel alerts={[alert]} />);
    const toggle = screen.getByLabelText('Expand alerts');
    expect(toggle.getAttribute('aria-expanded')).toBe('false');
    expect(screen.getByText('Emergency alert remains active.')).toBeTruthy();
    fireEvent.click(toggle);
    expect(screen.getByLabelText('Collapse alerts').getAttribute('aria-expanded')).toBe('true');
    expect(screen.getByText(alert.title).closest('[hidden]')).toBeNull();
  });
});

function audioMock() {
  const start = vi.fn(), stop = vi.fn(), resume = vi.fn(async () => {});
  class MockContext {
    state = 'running'; currentTime = 0; destination = {};
    resume = resume; close = vi.fn(async () => {});
    createOscillator = vi.fn(() => ({ type: '', frequency: { setValueAtTime: vi.fn() }, connect: vi.fn(() => ({ connect: vi.fn() })), start, stop, disconnect: vi.fn() }));
    createGain = vi.fn(() => ({ gain: { setValueAtTime: vi.fn(), cancelScheduledValues: vi.fn(), exponentialRampToValueAtTime: vi.fn() }, disconnect: vi.fn() }));
  }
  vi.stubGlobal('AudioContext', MockContext);
  return { start, stop, resume };
}
describe('user-enabled sound', () => {
  it('never creates audio before enable, signals HIGH then EMERGENCY, and mute stops playback', async () => {
    const mock = audioMock(), sound = new AlertSound();
    expect(sound.play('EMERGENCY')).toBe(false); expect(mock.start).not.toHaveBeenCalled();
    await sound.enable(); expect(mock.resume).toHaveBeenCalledOnce();
    expect(sound.play('HIGH')).toBe(true); expect(mock.start).toHaveBeenCalledTimes(1);
    expect(sound.play('EMERGENCY')).toBe(true); expect(mock.start).toHaveBeenCalledTimes(3);
    sound.disable(); expect(sound.play('EMERGENCY')).toBe(false);
    expect(mock.stop).toHaveBeenCalled();
    sound.dispose(); vi.unstubAllGlobals();
  });
});

function mockEndpoints(value = snapshot()) {
  vi.spyOn(api, 'devices').mockResolvedValue([{ id: 'SOFTWARE-DEVICE', deviceUid: 'pico2w-01', isSimulation: value.source === 'simulation', connectionStatus: 'online', lastSeenAt: value.receivedAt!, hardwareBoard: value.hardwareBoard, source: value.deviceSource }]);
  vi.spyOn(api, 'latestTelemetry').mockResolvedValue(value);
  vi.spyOn(api, 'telemetryHistory').mockResolvedValue(readings());
  vi.spyOn(api, 'latestRisk').mockResolvedValue(value.risk!);
  vi.spyOn(api, 'riskHistory').mockResolvedValue([]);
  vi.spyOn(api, 'mlStatus').mockResolvedValue(incompatible);
  vi.spyOn(api, 'latestMlPrediction').mockResolvedValue({ status: 'unavailable' });
  vi.spyOn(api, 'alerts').mockResolvedValue([]);
}
async function flush() { await act(async () => { await Promise.resolve(); await Promise.resolve(); }); }
describe('integrated dashboard controls', () => {
  it('places deterministic state first and shows the physical map without grid controls', async () => {
    mockEndpoints(snapshot(0, 'EMERGENCY')); render(<DashboardPage />); await flush();
    expect(screen.getByLabelText('Connection freshness').textContent).toBe('ONLINE');
    expect(screen.getByText('EMERGENCY · prototype monitoring condition')).toBeTruthy();
    const risk = screen.getByText('Deterministic RiskEngine Pressure Risk');
    expect(risk.compareDocumentPosition(screen.getByLabelText('AI Advisory Pressure-Risk Classification')) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(screen.getByLabelText('4-Zone Physical Pressure Map')).toBeTruthy();
    expect((screen.getByLabelText('Monitoring device') as HTMLSelectElement).value).toBe('pico2w-01');
    expect(screen.getByText('Software simulation')).toBeTruthy();
    expect(screen.queryByLabelText(/resolution/i)).toBeNull();
    expect(api.latestTelemetry).toHaveBeenCalledTimes(1);
    expect(screen.getByText('None · v1 detection-only')).toBeTruthy();
  });
  it('labels connected Pico telemetry with its board source metadata', async () => {
    const value = snapshot();
    value.source = 'hardware';
    value.deviceSource = 'raspberry_pi_pico_2w';
    value.hardwareBoard = 'Raspberry Pi Pico 2 W';
    mockEndpoints(value);
    render(<DashboardPage />); await flush();
    const deviceCard = screen.getByText('Device / source').parentElement!;
    expect(within(deviceCard).getByText('pico2w-01')).toBeTruthy();
    expect(screen.getByText('Raspberry Pi Pico 2 W')).toBeTruthy();
    expect(screen.getByText('PICO 2 W · hardware declared')).toBeTruthy();
  });
  it('continues aging the same packet despite successful polls; endpoint failure removes LIVE status', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval', 'performance'] });
    mockEndpoints(); render(<DashboardPage />); await flush();
    // Server calculates increasing age for the unchanged receipt, even though polling succeeds.
    vi.mocked(api.latestTelemetry).mockResolvedValue(snapshot(16));
    await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
    expect(screen.getByLabelText('Connection freshness').textContent).toBe('STALE');
    expect(screen.getByText('LAST KNOWN / NOT LIVE')).toBeTruthy();
    vi.mocked(api.latestTelemetry).mockRejectedValue(new Error('endpoint failed'));
    await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
    expect(screen.getByLabelText('Connection freshness').textContent).toBe('OFFLINE');
  });
  it('sound control requires a user click and mute suppresses future audio', async () => {
    window.localStorage.removeItem('ulcersShield.soundEnabled');
    const mock = audioMock(); mockEndpoints(); render(<DashboardPage />); await flush();
    expect(mock.start).not.toHaveBeenCalled();
    await act(async () => { fireEvent.click(screen.getByLabelText('Enable alert sounds')); });
    expect(screen.getByLabelText('Mute alert sounds').getAttribute('aria-pressed')).toBe('true');
    expect(window.localStorage.getItem('ulcersShield.soundEnabled')).toBe('true');
    expect(mock.start).toHaveBeenCalledOnce();
    await act(async () => { fireEvent.click(screen.getByLabelText('Mute alert sounds')); });
    expect(screen.getByLabelText('Enable alert sounds').getAttribute('aria-pressed')).toBe('false');
    expect(window.localStorage.getItem('ulcersShield.soundEnabled')).toBe('false');
    vi.unstubAllGlobals();
  });
  it('restores the saved sound preference and scopes dark mode over the full page', async () => {
    window.localStorage.setItem('ulcersShield.soundEnabled', 'true');
    const mock = audioMock();
    const value = snapshot(); value.systemFaults = ['adc_fault'];
    mockEndpoints(value); render(<DashboardPage />); await flush();
    expect(screen.getByLabelText('Mute alert sounds').getAttribute('aria-pressed')).toBe('true');
    expect(mock.start).not.toHaveBeenCalled();
    await act(async () => { fireEvent.pointerDown(document.body); await Promise.resolve(); });
    expect(mock.resume).toHaveBeenCalledOnce();
    expect(mock.start).toHaveBeenCalledOnce();
    fireEvent.click(screen.getByRole('button', { name: 'Dark mode' }));
    expect(screen.getByRole('main').parentElement?.className).toContain('dark');
    expect(screen.getByText(/Operational faults:/).className).toContain('fault-notice');
    const riskTitle = screen.getByText('Deterministic RiskEngine Pressure Risk');
    expect(riskTitle.parentElement?.className).toContain('dark:bg-orange-900');
    vi.unstubAllGlobals();
  });
  it('stopped packet reception ages out even while the next poll hangs', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval', 'performance'] });
    mockEndpoints(); render(<DashboardPage />); await flush();
    vi.mocked(api.latestTelemetry).mockImplementation(() => new Promise(() => {}));
    await act(async () => { await vi.advanceTimersByTimeAsync(16000); });
    expect(screen.getByLabelText('Connection freshness').textContent).toBe('STALE');
    expect(screen.getByText('LAST KNOWN / NOT LIVE')).toBeTruthy();
    await act(async () => { await vi.advanceTimersByTimeAsync(45000); });
    expect(screen.getByLabelText('Connection freshness').textContent).toBe('OFFLINE');
  });
  it('a secondary endpoint failure cannot leave retained risk marked LIVE', async () => {
    mockEndpoints(); vi.mocked(api.mlStatus).mockRejectedValue(new Error('model endpoint failed'));
    render(<DashboardPage />); await flush();
    expect(screen.getByLabelText('Connection freshness').textContent).toBe('OFFLINE');
    expect(screen.getByText('LAST KNOWN / NOT LIVE')).toBeTruthy();
  });
});

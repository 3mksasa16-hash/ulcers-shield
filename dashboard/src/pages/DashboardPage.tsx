import { useEffect, useMemo, useRef, useState } from 'react';
import { api } from '../api';
import { AIAdvisory } from '../components/AIAdvisory';
import { AlertsPanel } from '../components/alerts/AlertsPanel';
import { HistoryChart } from '../components/charts/HistoryChart';
import { PhysicalPressureMap } from '../components/pressure/PhysicalPressureMap';
import { RiskBadge } from '../components/RiskBadge';
import { StatCard } from '../components/StatCard';
import { AlertSound } from '../services/alertSound';
import { freshness, pressureAlertLevel, pressureTrend } from '../services/monitoring';
import { OUTPUT_SEMANTICS } from '../project';
import type { AlertItem, DeviceSummary, LatestTelemetry, MLStatus, PressureReading, RiskHistoryPoint, RiskLatest } from '../types';

const DEFAULT_DEVICE = import.meta.env.VITE_DEVICE_ID || 'pico2w-01';
const PICO_2W_SOURCE = 'raspberry_pi_pico_2w';
function configuredMs(value: string | undefined, fallback: number, minimum: number) {
  const parsed = Number(value);
  return Number.isFinite(parsed) && parsed >= minimum ? parsed : fallback;
}
const POLL_MS = configuredMs(import.meta.env.VITE_POLL_INTERVAL_MS, 1000, 250);
const STALE_MS = configuredMs(import.meta.env.VITE_STALE_AFTER_MS, 15000, POLL_MS * 2);
const OFFLINE_MS = configuredMs(import.meta.env.VITE_OFFLINE_AFTER_MS, 60000, STALE_MS + 1);
const SOUND_PREFERENCE_KEY = 'ulcersShield.soundEnabled';
function readSoundPreference() {
  try { return window.localStorage.getItem(SOUND_PREFERENCE_KEY) === 'true'; }
  catch { return false; }
}
function storeSoundPreference(enabled: boolean) {
  try { window.localStorage.setItem(SOUND_PREFERENCE_KEY, String(enabled)); }
  catch { /* Sound still works when browser storage is unavailable. */ }
}
const scenarios = [['normal', 'Normal'], ['elevated_pressure', 'Elevated'], ['high_pressure', 'High pressure'],
  ['prolonged_high_pressure', 'Prolonged'], ['increasing_pressure', 'Increasing'], ['pressure_recovery', 'Recovery'],
  ['high_temperature', 'High temperature'], ['sensor_fault', 'Sensor fault'], ['communication_failure', 'Network fault'], ['emergency', 'Emergency']] as const;
const formatDate = (value?: string | null) => value && Number.isFinite(Date.parse(value)) ? new Date(value).toLocaleString() : 'Unavailable';

export function DashboardPage() {
  const [deviceId, setDeviceId] = useState(DEFAULT_DEVICE);
  const [devices, setDevices] = useState<DeviceSummary[]>([]);
  const [snapshot, setSnapshot] = useState<LatestTelemetry | null>(null);
  const [history, setHistory] = useState<PressureReading[]>([]);
  const [riskHistory, setRiskHistory] = useState<RiskHistoryPoint[]>([]);
  const [risk, setRisk] = useState<RiskLatest>({ deviceId, riskLevel: 'UNKNOWN', overallRiskScore: 0 });
  const [modelStatus, setModelStatus] = useState<MLStatus | null>(null);
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [darkMode, setDarkMode] = useState(false);
  const [soundEnabled, setSoundEnabled] = useState(readSoundPreference);
  const [audioReady, setAudioReady] = useState(false);
  const [soundError, setSoundError] = useState<string | null>(null);
  const [failed, setFailed] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [simulation, setSimulation] = useState<string | null>(null);
  const [simulationMessage, setSimulationMessage] = useState<string | null>(null);
  const [receivedMonotonic, setReceivedMonotonic] = useState(0);
  const [clockNow, setClockNow] = useState(performance.now());
  const sound = useRef(new AlertSound());
  const previousAlarm = useRef('');
  const epoch = useRef(0);
  const pending = useRef(false);
  const mounted = useRef(true);
  const connection = freshness(snapshot, clockNow - receivedMonotonic, failed, STALE_MS, OFFLINE_MS);
  const activeDevice = devices.find(d => d.deviceUid === deviceId);
  const dataSource = snapshot?.source ?? 'unknown';
  const deviceSource = snapshot?.deviceSource ?? activeDevice?.source
    ?? (dataSource === 'simulation' ? 'simulation'
      : deviceId === DEFAULT_DEVICE ? PICO_2W_SOURCE : 'unknown');
  const deviceSourceLabel = deviceSource === PICO_2W_SOURCE
    ? 'Raspberry Pi Pico 2 W'
    : deviceSource === 'simulation' ? 'Software simulation' : 'Unknown device source';
  const activeAlerts = alerts.filter(a => a.status === 'active' && (a.device_id === activeDevice?.id || a.device_id === deviceId));
  const emergencyAlert = activeAlerts.some(a => pressureAlertLevel(a) === 'EMERGENCY');
  const emergency = risk.riskLevel === 'EMERGENCY' || emergencyAlert;
  const alarmLevel = emergency ? 'EMERGENCY' : risk.riskLevel === 'HIGH' || activeAlerts.some(a => pressureAlertLevel(a) === 'HIGH') ? 'HIGH' : '';
  const pressureData = useMemo(() => pressureTrend(history), [history]);
  const temperatureData = useMemo(() => {
    const byTime = new Map<string, { timestamp: string; value: number }>();
    history.slice().reverse().forEach(r => {
      if (r.timestamp && typeof r.temperatureCelsius === 'number' && Number.isFinite(r.temperatureCelsius))
        byTime.set(r.timestamp, { timestamp: new Date(r.timestamp).toLocaleTimeString(), value: r.temperatureCelsius });
    });
    return [...byTime.values()];
  }, [history]);
  const riskData = useMemo(() => riskHistory.slice().reverse().map(r => ({ timestamp: formatDate(r.timestamp), value: r.overallRiskScore })), [riskHistory]);
  async function refresh() {
    if (pending.current) return;
    pending.current = true;
    const generation = epoch.current;
    setLoading(true);
    try {
      const results = await Promise.allSettled([api.devices(), api.latestTelemetry(encodeURIComponent(deviceId)),
        api.telemetryHistory(encodeURIComponent(deviceId)), api.latestRisk(encodeURIComponent(deviceId)),
        api.riskHistory(encodeURIComponent(deviceId)), api.mlStatus(), api.latestMlPrediction(encodeURIComponent(deviceId)), api.alerts()]);
      if (!mounted.current || generation !== epoch.current) return;
      const [deviceList, latest, telemetry, currentRisk, timeline, model, _prediction, alertList] = results;
      const hasCurrentEdgePrediction = latest.status === 'fulfilled'
        && Boolean((latest.value as LatestTelemetry).onDeviceAi);
      const secondaryFailure = results.slice(2).some(result => result.status === 'rejected');
      const anyFailure = deviceList.status === 'rejected' || latest.status === 'rejected'
        || (secondaryFailure && !hasCurrentEdgePrediction);
      setFailed(anyFailure);
      setError(anyFailure ? 'Device list or latest telemetry failed. Retained values are not live.' : null);
      if (deviceList.status === 'fulfilled') setDevices(deviceList.value as DeviceSummary[]);
      if (latest.status === 'fulfilled') {
        const value = latest.value as LatestTelemetry;
        if (value.deviceId !== deviceId || !Array.isArray(value.readings)) throw new Error('Telemetry identity/schema mismatch');
        setSnapshot(value);
        const received = performance.now();
        setReceivedMonotonic(received); setClockNow(received);
        const candidate = value.risk ?? (currentRisk.status === 'fulfilled' ? currentRisk.value as RiskLatest : null);
        setRisk(candidate && candidate.deviceId === deviceId && candidate.timestamp === value.timestamp
          ? candidate : { deviceId, riskLevel: 'UNKNOWN', overallRiskScore: 0 });
      }
      if (telemetry.status === 'fulfilled') setHistory(telemetry.value as PressureReading[]);
      if (timeline.status === 'fulfilled') setRiskHistory(timeline.value as RiskHistoryPoint[]);
      setModelStatus(model.status === 'fulfilled' ? model.value as MLStatus : null);
      if (alertList.status === 'fulfilled') setAlerts(alertList.value as AlertItem[]);
    } catch (err) {
      if (mounted.current && generation === epoch.current) { setFailed(true); setError(err instanceof Error ? err.message : 'Monitoring failed'); }
    } finally {
      pending.current = false;
      if (mounted.current && generation === epoch.current) setLoading(false);
    }
  }

  useEffect(() => {
    mounted.current = true;
    const tick = window.setInterval(() => setClockNow(performance.now()), 250);
    return () => { mounted.current = false; window.clearInterval(tick); sound.current.dispose(); };
  }, []);
  useEffect(() => {
    epoch.current += 1;
    setSnapshot(null); setFailed(true); setHistory([]); setRiskHistory([]); setAlerts([]);
    setRisk({ deviceId, riskLevel: 'UNKNOWN', overallRiskScore: 0 });
    void refresh();
    const poll = window.setInterval(() => void refresh(), POLL_MS);
    return () => { epoch.current += 1; window.clearInterval(poll); };
  }, [deviceId]);
  useEffect(() => {
    const key = soundEnabled && audioReady && connection.live ? alarmLevel : '';
    if (key && key !== previousAlarm.current) sound.current.play(key);
    previousAlarm.current = key;
  }, [alarmLevel, soundEnabled, audioReady, connection.live]);

  useEffect(() => {
    if (!soundEnabled || audioReady) return;
    const unlockOnGesture = (event: Event) => {
      const target = event.target;
      if (target instanceof Element && target.closest('[data-sound-toggle]')) return;
      window.removeEventListener('pointerdown', unlockOnGesture);
      window.removeEventListener('keydown', unlockOnGesture);
      void sound.current.enable().then(() => {
        if (mounted.current) { setAudioReady(true); setSoundError(null); }
      }).catch(err => {
        if (mounted.current) setSoundError(err instanceof Error ? err.message : 'Audio unavailable');
      });
    };
    window.addEventListener('pointerdown', unlockOnGesture);
    window.addEventListener('keydown', unlockOnGesture);
    return () => {
      window.removeEventListener('pointerdown', unlockOnGesture);
      window.removeEventListener('keydown', unlockOnGesture);
    };
  }, [soundEnabled, audioReady]);

  async function toggleSound() {
    if (soundEnabled) {
      sound.current.disable();
      setAudioReady(false);
      setSoundEnabled(false);
      storeSoundPreference(false);
      return;
    }
    try {
      // This call runs inside the user's click gesture, allowing browsers to
      // create and resume Web Audio without an autoplay rejection.
      await sound.current.enable();
      if (mounted.current) {
        setSoundEnabled(true);
        setAudioReady(true);
        storeSoundPreference(true);
        setSoundError(null);
      }
    }
    catch (err) { setSoundError(err instanceof Error ? err.message : 'Audio unavailable'); }
  }
  async function runSimulation(scenario: string) {
    setSimulation(scenario); setSimulationMessage(null);
    try { await api.simulate({ scenario, deviceId: DEFAULT_DEVICE });
      setSimulationMessage('Synthetic simulation accepted; no physical measurements');
      if (deviceId !== DEFAULT_DEVICE) setDeviceId(DEFAULT_DEVICE); else await refresh();
    } catch (err) { setError(err instanceof Error ? err.message : 'Simulation request failed'); }
    finally { setSimulation(null); }
  }

  return <div className={darkMode ? 'dark min-h-screen bg-slate-950 text-slate-50' : 'min-h-screen bg-slate-100 text-slate-950'}>
    <main className="min-h-screen bg-slate-100 text-slate-950 dark:bg-slate-950 dark:text-slate-50">
    <div className="mx-auto max-w-screen-2xl">
      <header className="border-b border-slate-200 bg-white px-5 py-4 dark:border-slate-800 dark:bg-slate-950">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div><h1 className="text-xl font-semibold">Ulcers Shield · Detection-only monitoring</h1>
            <p className="mt-1 text-xs">Four pressure locations · Pico 2 W edge model path implemented; sensing, calibration and wireless operation not physically verified</p></div>
          <nav className="flex flex-wrap items-center gap-2"><a className="control" href="/reports">Reports</a><a className="control" href="/settings">Settings</a>
            <button className="control" onClick={() => setDarkMode(v => !v)}>{darkMode ? 'Light mode' : 'Dark mode'}</button>
            <button data-sound-toggle className={`control ${soundEnabled ? 'sound-control-active' : ''}`} onClick={() => void toggleSound()} aria-pressed={soundEnabled} aria-label={soundEnabled ? 'Mute alert sounds' : 'Enable alert sounds'}>{soundEnabled ? 'Sound on' : 'Sound off'}</button>
            <button className="control" onClick={() => void refresh()} disabled={loading}>{loading ? 'Refreshing' : 'Refresh'}</button></nav>
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-3 text-sm">
          <label>Device <select className="control ml-2" aria-label="Monitoring device" value={deviceId} onChange={e => setDeviceId(e.target.value)}>
            {[...new Set([deviceId, DEFAULT_DEVICE, ...devices.map(d => d.deviceUid)])].map(id => <option key={id} value={id}>{id}</option>)}</select></label>
          <span className={`status-pill ${connection.live ? 'status-good' : connection.state === 'STALE' ? 'status-warn' : 'status-danger'}`} role="status" aria-label="Connection freshness">{connection.state}</span>
          <span className="status-pill status-info">{dataSource === 'simulation' ? 'SIMULATION · synthetic data' : deviceSource === PICO_2W_SOURCE ? 'PICO 2 W · hardware declared' : dataSource === 'hardware' ? 'HARDWARE-declared · unverified' : 'SOURCE UNKNOWN'}</span>
          <span>{connection.ageMs === null ? 'Packet age unavailable' : `Last packet received ${(connection.ageMs / 1000).toFixed(1)} s ago`}</span>
        </div>
        <p className="mt-2 text-xs">{connection.reason}</p>
        {error && <p className="mt-2 text-sm text-red-700 dark:text-red-300" role="alert">{error}</p>}
        {soundError && <p className="mt-2 text-sm text-amber-700 dark:text-amber-300" role="status">Sound unavailable: {soundError}</p>}
      </header>
      <section className="space-y-4 p-5">
        {emergency && <div className="emergency-banner" role="alert"><div><strong>EMERGENCY · prototype monitoring condition</strong>
          <p className="mt-1 text-sm">{connection.live ? 'Deterministic pressure-risk / active pressure alert' : 'LAST KNOWN EMERGENCY — stale/offline; current condition unknown'}</p></div></div>}
        <RiskBadge level={risk.riskLevel} score={risk.overallRiskScore} live={connection.live && risk.riskLevel !== 'UNKNOWN'} />
        {(snapshot?.systemFaults?.length ?? 0) > 0 && <p className="panel fault-notice text-sm" role="alert">Operational faults: {snapshot?.systemFaults?.join(', ')}. Fault severity is not independent pressure ground truth or an AI prediction.</p>}
        <div className="grid gap-3 md:grid-cols-3">
          <StatCard title="Device / source" value={deviceId} detail={deviceSourceLabel} />
          <StatCard title="Collection session" value={snapshot?.sessionId ?? 'None · v1 detection-only'} detail="v2 sessions remain separate collection records; no session identity is invented" />
          <StatCard title="DHT11 temperature / humidity" value={`${snapshot?.temperatureCelsius != null ? `${snapshot.temperatureCelsius.toFixed(1)} °C` : 'Temp unavailable'} · ${snapshot?.humidityPercent != null ? `${snapshot.humidityPercent.toFixed(1)}% RH` : 'humidity unavailable'}`} detail={`${connection.live ? 'Recent packet' : 'Last known'} · optional environment sensor`} />
        </div>
        <div className="grid gap-4 xl:grid-cols-[minmax(0,1.6fr)_minmax(320px,1fr)]">
          <div className="space-y-4">
            <PhysicalPressureMap readings={snapshot?.readings ?? []} riskLevel={risk.riskLevel} live={connection.live} />
            <HistoryChart title="P1–P4 normalized pressure trends" data={pressureData} dataKey="P1" series={['P1', 'P2', 'P3', 'P4']} />
            <div className="grid gap-4 md:grid-cols-2"><HistoryChart title="Deterministic risk trend" data={riskData} dataKey="value" color="#dc2626" />
              <HistoryChart title="Temperature context · °C" data={temperatureData} dataKey="value" temperature color="#b45309" /></div>
          </div>
          <aside className="space-y-4">
            <AIAdvisory status={modelStatus} onDevicePrediction={connection.live ? snapshot?.onDeviceAi : null} />
            <section className="panel"><h2 className="section-title">Packet and session details</h2>
              <dl className="mt-3 space-y-2 text-sm"><div><dt>Backend receipt (UTC)</dt><dd>{formatDate(snapshot?.receivedAt)}</dd></div>
                <div><dt>Device timestamp (clock unverified)</dt><dd>{formatDate(snapshot?.timestamp)}</dd></div>
                <div><dt>Packet sequence</dt><dd>{snapshot?.sequenceNumber ?? 'Unavailable'}</dd></div>
                <div><dt>Device last seen (heartbeat may differ)</dt><dd>{formatDate(activeDevice?.lastSeenAt)}</dd></div></dl>
              <p className="mt-3 text-xs">{snapshot?.sessionNote ?? 'Waiting for detection telemetry; no collection session loaded'}</p></section>
            <AlertsPanel alerts={activeAlerts} />
            <section className="panel"><h2 className="section-title">Simulation controls</h2><p className="section-subtitle">SIMULATION ONLY · writes synthetic v1 detection packets tagged as simulation, never hardware sessions.</p>
              <div className="mt-3 grid gap-2 sm:grid-cols-2">{scenarios.map(([scenario, label]) => <button key={scenario} className="simulation-button" disabled={simulation !== null}
                aria-label={`Run ${label} simulation`} onClick={() => void runSimulation(scenario)}>{simulation === scenario ? 'Running…' : label}</button>)}</div>
              {simulationMessage && <p className="mt-3 text-xs">{simulationMessage}</p>}</section>
          </aside>
        </div>
        <p className="text-xs text-slate-500">{OUTPUT_SEMANTICS} Groningen results describe a posture/load proxy on held-out participants, not clinical accuracy or verified hardware performance.</p>
      </section>
    </div>
    </main>
  </div>;
}

import type { LatestTelemetry, MLPrediction, MLStatus } from '../types';

export function AIAdvisory({ status, prediction, onDevicePrediction }: {
  status: MLStatus | null;
  prediction?: MLPrediction | null;
  onDevicePrediction?: LatestTelemetry['onDeviceAi'];
}) {
  if (onDevicePrediction) {
    return <section className="panel" aria-label="AI Advisory Pressure-Risk Classification">
      <div className="flex items-start justify-between gap-3">
        <h2 className="section-title">AI Advisory Pressure-Risk Classification</h2>
        <span className="status-pill status-good">Live · Pico 2 W</span>
      </div>
      <p className="mt-3 text-sm">On-device class: <strong>{onDevicePrediction.riskClass}</strong>
        {` · ${(onDevicePrediction.confidence * 100).toFixed(1)}% confidence`}</p>
      <dl className="mt-3 grid grid-cols-2 gap-2 text-xs">
        {Object.entries(onDevicePrediction.probabilities).map(([label, value]) => <div key={label}>
          <dt>{label}</dt><dd>{(value * 100).toFixed(1)}%</dd>
        </div>)}
      </dl>
      <p className="mt-3 text-xs text-slate-500">Model {onDevicePrediction.modelVersion} · Features {onDevicePrediction.featureVersion}</p>
      <p className="mt-2 text-xs text-slate-500">Groningen posture/load proxy output; not a clinical diagnosis. This is the Pico's prediction, separate from the deterministic RiskEngine.</p>
    </section>;
  }
  if (prediction?.status === 'available' && prediction.riskLevel && status?.status === 'available') {
    const probabilities = prediction.probabilities ?? {};
    return <section className="panel" aria-label="AI Advisory Pressure-Risk Classification">
      <div className="flex items-start justify-between gap-3">
        <h2 className="section-title">AI Advisory Pressure-Risk Classification</h2>
        <span className="status-pill status-good">Server model</span>
      </div>
      <p className="mt-3 text-sm">Model class: <strong>{prediction.riskLevel}</strong>
        {prediction.confidence != null ? ` · ${(prediction.confidence * 100).toFixed(1)}% confidence` : ''}</p>
      <dl className="mt-3 grid grid-cols-2 gap-2 text-xs">
        {Object.entries(probabilities).map(([label, value]) => <div key={label}>
          <dt>{label}</dt><dd>{(value * 100).toFixed(1)}%</dd>
        </div>)}
      </dl>
      <p className="mt-3 text-xs text-slate-500">Model {prediction.modelVersion ?? 'unknown'} · Features {prediction.featureVersion ?? 'unknown'}</p>
      <p className="mt-2 text-xs text-slate-500">Groningen posture/load proxy output; not a clinical diagnosis. Separate from the deterministic RiskEngine.</p>
    </section>;
  }
  return <section className="panel" aria-label="AI Advisory Pressure-Risk Classification">
    <div className="flex items-start justify-between gap-3">
      <h2 className="section-title">AI Advisory Pressure-Risk Classification</h2>
      <span className="status-pill status-neutral">Unavailable</span>
    </div>
    <p className="mt-3 text-sm">No current on-device AI prediction is attached to the latest telemetry packet.</p>
    {status?.status === 'incompatible' && <p className="mt-2 text-sm">The historical server model has zero eligible current artifacts.</p>}
    <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">The backend does not substitute its deterministic RiskEngine result for an unavailable Pico prediction.</p>
    <p className="mt-2 text-xs text-slate-500">Deterministic RiskEngine output and fault alerts are separate from AI. No score is substituted.</p>
    <p className="mt-2 text-xs">Server model status: {status?.status ?? 'not fetched'}</p>
  </section>;
}

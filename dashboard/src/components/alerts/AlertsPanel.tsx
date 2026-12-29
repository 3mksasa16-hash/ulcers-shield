import { useState } from 'react';
import type { AlertItem } from '../../types';
import { pressureAlertLevel } from '../../services/monitoring';

const severityRank: Record<string, number> = { emergency: 4, critical: 3, high: 3, warning: 2, medium: 2, info: 1, low: 1 };

function severityClass(severity: string) {
  const normalized = severity.toLowerCase();
  if (normalized === 'emergency' || normalized === 'critical' || normalized === 'high') return 'status-danger';
  if (normalized === 'warning' || normalized === 'medium') return 'status-warn';
  return 'status-neutral';
}

export function AlertsPanel({ alerts }: { alerts: AlertItem[] }) {
  const [expanded, setExpanded] = useState(false);
  const activeCount = alerts.filter((alert) => alert.status === 'active').length;
  const highest = alerts.slice().sort((left, right) => (severityRank[right.severity.toLowerCase()] ?? 0) - (severityRank[left.severity.toLowerCase()] ?? 0))[0];
  const hasEmergency = alerts.some((alert) => pressureAlertLevel(alert) === 'EMERGENCY');

  return (
    <section className={`panel ${hasEmergency ? 'alert-panel-emergency' : ''}`}>
      <button className="alert-panel-toggle" type="button" onClick={() => setExpanded((value) => !value)} aria-expanded={expanded} aria-label={expanded ? 'Collapse alerts' : 'Expand alerts'}>
        <span className="flex items-center gap-2">
          <span className="section-title">Alerts</span>
          <span className="text-xs text-slate-500 dark:text-slate-400">{activeCount} active</span>
          {highest && <span className={`status-pill ${severityClass(highest.severity)}`}>{highest.severity}</span>}
        </span>
        <span className={`alert-chevron ${expanded ? 'open' : ''}`} aria-hidden="true">⌄</span>
      </button>
      {!expanded && hasEmergency && <div className="mt-3 text-xs font-semibold text-red-700 dark:text-red-300">Emergency alert remains active.</div>}
      <div className={`alert-panel-content ${expanded ? 'expanded' : ''}`} hidden={!expanded}>
        <div className="mt-3 space-y-3">
          {alerts.length === 0 && <p className="text-sm text-slate-500 dark:text-slate-400">No alerts recorded.</p>}
          {alerts.slice(0, 8).map((alert) => {
            const source = typeof alert.context?.source === 'string' ? alert.context.source : alert.type;
            return (
              <article key={alert.id} className="alert-item">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="font-medium">{alert.title}</div>
                    <div className="mt-1 text-xs text-slate-500 dark:text-slate-400">Source: {source}</div>
                  </div>
                  <span className={`status-pill ${severityClass(alert.severity)}`}>{pressureAlertLevel(alert) || alert.severity}</span>
                </div>
                <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">{alert.message}</p>
                <p className="mt-2 text-xs text-slate-400">{alert.status} · {new Date(alert.created_at).toLocaleString()}</p>
              </article>
            );
          })}
        </div>
      </div>
    </section>
  );
}

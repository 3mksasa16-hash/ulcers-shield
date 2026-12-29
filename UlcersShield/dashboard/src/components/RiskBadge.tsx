export function RiskBadge({ level, score, live = false }: { level: string; score: number; live?: boolean }) {
  const colors: Record<string, string> = {
    LOW: 'border-emerald-300 bg-emerald-50 text-emerald-900 dark:border-emerald-400 dark:bg-emerald-900 dark:text-emerald-50',
    MEDIUM: 'border-amber-300 bg-amber-50 text-amber-900 dark:border-amber-400 dark:bg-amber-900 dark:text-amber-50',
    HIGH: 'border-orange-400 bg-orange-50 text-orange-900 dark:border-orange-400 dark:bg-orange-900 dark:text-orange-50',
    EMERGENCY: 'border-red-500 bg-red-50 text-red-900 dark:border-red-400 dark:bg-red-900 dark:text-red-50',
    UNKNOWN: 'border-slate-200 bg-slate-50 text-slate-800 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200',
  };
  const scorePercent = Math.min(100, Math.max(0, Math.round(score * 100)));

  return (
    <div className={`border p-5 ${colors[level] ?? colors.UNKNOWN}`}>
      <div className="text-xs font-semibold uppercase tracking-wide">Deterministic RiskEngine Pressure Risk</div>
      <div className="mt-2 text-3xl font-semibold">{level}</div>
      <div className="mt-1 text-sm font-semibold">{live ? 'LIVE · recent packet receipt' : 'LAST KNOWN / NOT LIVE'}</div>
      <div className="mt-2 h-2 bg-white/70 dark:bg-slate-950/70" role="meter" aria-label="Deterministic pressure risk score" aria-valuemin={0} aria-valuemax={100} aria-valuenow={scorePercent}>
        <div className="h-full bg-current" style={{ width: `${scorePercent}%` }} />
      </div>
      <div className="mt-2 text-sm">Deterministic score {scorePercent}%</div>
    </div>
  );
}

export function StatCard({ title, value, detail, tone = 'neutral' }: { title: string; value: string; detail?: string; tone?: 'neutral' | 'good' | 'warn' | 'danger' | 'info' }) {
  const tones = {
    neutral: 'border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-950',
    good: 'border-emerald-200 bg-emerald-50 dark:border-emerald-800 dark:bg-emerald-950/30',
    warn: 'border-amber-200 bg-amber-50 dark:border-amber-800 dark:bg-amber-950/30',
    danger: 'border-red-200 bg-red-50 dark:border-red-800 dark:bg-red-950/30',
    info: 'border-sky-200 bg-sky-50 dark:border-sky-800 dark:bg-sky-950/30',
  };

  return (
    <div className={`border p-4 ${tones[tone]}`}>
      <div className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">{title}</div>
      <div className="mt-2 text-2xl font-semibold text-slate-950 dark:text-slate-50">{value}</div>
      {detail && <div className="mt-1 text-sm text-slate-600 dark:text-slate-300">{detail}</div>}
    </div>
  );
}

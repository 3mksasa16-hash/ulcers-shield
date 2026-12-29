import { Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';

export function HistoryChart({ data, dataKey, title = 'Pressure Trend', color = '#2563eb', series, temperature = false }: { data: any[]; dataKey: string; title?: string; color?: string; series?: string[]; temperature?: boolean }) {
  return (
    <section className="panel">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="section-title">{title}</h2>
        <span className="text-xs text-slate-500 dark:text-slate-400">{data.length} points</span>
      </div>
      <div className="h-60">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data}>
            <XAxis dataKey="timestamp" hide />
            <YAxis domain={temperature ? ['auto', 'auto'] : [0, 1]} width={40} unit={temperature ? '°C' : undefined} tick={{ fontSize: 12 }} />
            <Tooltip />
            {(series ?? [dataKey]).map((key, i) => <Line key={key} name={key} type="linear" dataKey={key} stroke={series ? ['#0f766e', '#2563eb', '#b45309', '#be123c'][i] : color} strokeWidth={2} dot={false} connectNulls={false} />)}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </section>
  );
}

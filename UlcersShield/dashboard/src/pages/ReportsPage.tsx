import { useEffect, useState } from 'react';
import { api } from '../api';

export function ReportsPage() {
  const [reports, setReports] = useState<any[]>([]);
  useEffect(() => { api.reports().then(setReports).catch(() => setReports([])); }, []);
  return (
    <main className="p-6">
      <h1 className="text-2xl font-bold">Reports</h1>
      <p className="mt-1 text-sm text-slate-500">Assistive monitoring summaries describe normalized pressure and controlled prototype pressure-risk conditions.</p>
      <div className="mt-6 space-y-3">
        {reports.map((report) => <div key={report.id} className="rounded-2xl bg-white p-4 shadow-sm">{report.reportType} • {report.status} • {new Date(report.createdAt).toLocaleString()}</div>)}
      </div>
    </main>
  );
}

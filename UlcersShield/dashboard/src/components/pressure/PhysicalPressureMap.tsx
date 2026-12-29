import type { PressureReading, RiskLatest } from '../../types';

const SENSORS = [
  ['P1', 'upper_left', 'Lower Back'],
  ['P2', 'upper_right', 'Hip Region'],
  ['P3', 'lower_left', 'Tailbone / Sacrum'],
  ['P4', 'lower_right', 'Upper Thighs'],
] as const;

const SEVERITY_STYLE: Record<RiskLatest['riskLevel'], string> = {
  LOW: 'border-emerald-500 bg-emerald-50 text-emerald-950 dark:bg-emerald-950 dark:text-emerald-100',
  MEDIUM: 'border-amber-500 bg-amber-50 text-amber-950 dark:bg-amber-950 dark:text-amber-100',
  HIGH: 'border-orange-600 bg-orange-50 text-orange-950 dark:bg-orange-950 dark:text-orange-100',
  EMERGENCY: 'border-red-600 bg-red-50 text-red-950 dark:bg-red-950 dark:text-red-100',
  UNKNOWN: 'border-slate-300 bg-slate-50 text-slate-700 dark:bg-slate-900 dark:text-slate-200',
};

export function PhysicalPressureMap({ readings, riskLevel = 'UNKNOWN', live = false }: {
  readings: PressureReading[]; riskLevel?: RiskLatest['riskLevel']; live?: boolean;
}) {
  return <section className="panel" aria-label="4-Zone Physical Pressure Map">
    <div>
      <h2 className="section-title">4-Zone Physical Pressure Map</h2>
      <p className="section-subtitle">Four real Velostat sensors · normalized pressure, 0–1 (not kPa) · {live ? 'Recent packet' : 'Last known / unavailable'}</p>
    </div>
    <div className="mt-4 w-full max-w-[460px] mx-auto aspect-square grid grid-cols-2 grid-rows-2 gap-3">
      {SENSORS.map(([id, zone, label]) => {
        const matches = readings.filter(reading => reading.sensorId === id && reading.zone === zone);
        const reading = matches.length === 1 ? matches[0] : null;
        const value = reading?.status !== 'fault' && typeof reading?.value === 'number'
          && Number.isFinite(reading.value) && reading.value >= 0 && reading.value <= 1 ? reading.value : null;
        return <article key={id}
          className={`sensor-card aspect-square w-full h-full min-w-0 flex flex-col justify-between p-4 max-[400px]:p-2 border-2 ${SEVERITY_STYLE[riskLevel]}`}
          data-testid={`physical-${id}`}>
          <div className="-mx-1 flex items-center justify-between gap-1 sm:mx-0 sm:gap-2">
            <span aria-label={`Sensor ${id}`}
              className="flex h-8 w-8 aspect-square shrink-0 items-center justify-center rounded-md border border-current text-sm font-bold leading-none whitespace-nowrap sm:h-11 sm:w-11 sm:text-base">
              {id}
            </span>
            <span className="shrink-0 whitespace-nowrap rounded-full border border-current px-1 py-0.5 text-[9px] sm:px-2 sm:py-1 sm:text-xs">{riskLevel}</span>
          </div>
          <div className="min-w-0 py-1">
            <p className="break-words text-xs leading-tight sm:text-sm">{label}</p>
            <p className="mt-1 break-words text-2xl font-bold leading-tight sm:mt-2 sm:text-3xl">
              {value === null ? 'Unavailable' : value.toFixed(2)}
            </p>
          </div>
          <div className="min-w-0">
            <p className="break-words text-[9px] leading-tight sm:text-xs">
              {reading?.source === 'simulation' ? 'SIMULATION · synthetic reading'
                : reading?.source === 'hardware' ? 'HARDWARE-declared · physical operation unverified' : 'Source unknown / no packet'}
            </p>
            {reading?.status === 'fault' && <p className="break-words text-[9px] leading-tight sm:text-xs">Sensor fault · no valid reading</p>}
          </div>
        </article>;
      })}
    </div>
  </section>;
}

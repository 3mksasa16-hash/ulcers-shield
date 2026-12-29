/** Only explicit SIMULATION snapshots accepted by the temporary software API. */
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { render, cleanup, screen } from '@testing-library/react';
import { it, expect } from 'vitest';
import { PhysicalPressureMap } from '../src/components/pressure/PhysicalPressureMap';
import { RiskBadge } from '../src/components/RiskBadge';
import { AIAdvisory } from '../src/components/AIAdvisory';
import type { LatestTelemetry } from '../src/types';

const input = process.env.ULCS_SOFTWARE_SNAPSHOTS_FILE;
it.skipIf(!input)('measures correct rendering and render time for accepted software snapshots', () => {
  const snapshots = JSON.parse(readFileSync(input!, 'utf8')) as LatestTelemetry[];
  expect(snapshots.length).toBeGreaterThan(0);
  let correct = 0;
  const elapsed: number[] = [];
  snapshots.forEach((packet, i) => {
    expect(packet.source).toBe('simulation');
    expect(packet.freshnessKnown).toBe(true);
    expect(packet.readings).toHaveLength(4);
    const start = performance.now();
    render(<><RiskBadge level={packet.risk!.riskLevel} score={packet.risk!.overallRiskScore} live />
      <PhysicalPressureMap readings={packet.readings} live />
      <AIAdvisory status={null} /></>);
    elapsed.push(performance.now() - start);
    const sensorsCorrect = ['P1', 'P2', 'P3', 'P4'].every(id => {
      const value = packet.readings.find(r => r.sensorId === id)!.value!;
      return screen.getByTestId(`physical-${id}`).textContent!.includes(value.toFixed(2));
    });
    const valid = sensorsCorrect && screen.getByLabelText('4-Zone Physical Pressure Map') !== null
      && screen.getByText(packet.risk!.riskLevel) !== null
      && screen.getByLabelText('AI Advisory Pressure-Risk Classification').textContent!.includes('Unavailable');
    correct += Number(valid);
    cleanup();
  });
  const sorted = elapsed.slice().sort((a, b) => a - b);
  const p95 = sorted[Math.min(sorted.length - 1, Math.floor(.95 * sorted.length))];
  const output = process.env.ULCS_SOFTWARE_DISPLAY_RESULT;
  if (output) {
    if (existsSync(output)) throw new Error('Refusing to overwrite software display evidence');
    writeFileSync(output, JSON.stringify({ source: 'software_simulation', packets: snapshots.length, correct,
      percent_correct: 100 * correct / snapshots.length, render_p95_ms: p95, render_max_ms: Math.max(...elapsed),
      render_timings_ms: elapsed, date: process.env.ULCS_ASSESSMENT_DATE,
      method: 'JSDOM React DOM commit from temporary API-accepted simulation snapshots, rendering four physical pressure zones',
      physical_display_verified: false, physical_latency_measured: false }, null, 2));
  }
  expect(correct).toBe(snapshots.length);
});

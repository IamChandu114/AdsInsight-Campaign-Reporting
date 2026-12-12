import { Component, computed, inject, signal } from '@angular/core';
import { DecimalPipe } from '@angular/common';
import { ApiService } from './api.service';
import { Anomaly, MetricRow } from './models';
import { scaleSeries, toPath } from './chart';

@Component({
  selector: 'app-root',
  imports: [DecimalPipe],
  templateUrl: './app.html',
  styleUrl: './app.css',
})
export class App {
  private api = inject(ApiService);
  readonly W = 720; readonly H = 220;
  daily = signal<MetricRow[]>([]);
  byCampaign = signal<MetricRow[]>([]);
  anomalies = signal<Anomaly[]>([]);
  status = signal('Enter your API key (if configured), then load data.');
  error = signal('');

  points = computed(() => scaleSeries(this.daily().map(d => d.cost), this.W, this.H));
  path = computed(() => toPath(this.points()));
  /** Dates flagged as cost anomalies (any campaign) are marked on the daily-cost line. */
  markers = computed(() => {
    const flagged = new Set(this.anomalies().filter(a => a.metric === 'cost').map(a => a.date));
    const pts = this.points();
    return this.daily().map((d, i) => ({ d: d.key, p: pts[i] })).filter(m => flagged.has(m.d));
  });

  setKey(v: string) { this.api.apiKey = v; }

  load() {
    this.error.set('');
    this.api.metrics('day').subscribe({
      next: r => { this.daily.set(r); this.status.set(`${r.length} days loaded`); },
      error: e => this.fail(e),
    });
    this.api.metrics('campaign').subscribe({ next: r => this.byCampaign.set(r), error: e => this.fail(e) });
    this.api.anomalies().subscribe({ next: r => this.anomalies.set(r), error: e => this.fail(e) });
  }

  async upload(ev: Event) {
    const file = (ev.target as HTMLInputElement).files?.[0];
    if (!file) return;
    this.api.ingestCsv(await file.text()).subscribe({
      next: r => { this.status.set(`Ingested: ${r.inserted} new, ${r.updated} updated, ${r.rejected} rejected`); this.load(); },
      error: e => this.fail(e),
    });
  }

  private fail(e: { status?: number; error?: { detail?: string } }) {
    this.error.set(e.status === 401 ? 'Invalid or missing API key (401).' : (e.error?.detail ?? `Request failed (${e.status ?? 'network'}).`));
  }
}

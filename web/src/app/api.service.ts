import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpHeaders } from '@angular/common/http';
import { Anomaly, MetricRow } from './models';

@Injectable({ providedIn: 'root' })
export class ApiService {
  private http = inject(HttpClient);
  apiKey = '';

  private headers() { return new HttpHeaders(this.apiKey ? { 'X-API-Key': this.apiKey } : {}); }
  metrics(groupBy: 'day' | 'campaign') {
    return this.http.get<MetricRow[]>(`/v1/metrics?group_by=${groupBy}`, { headers: this.headers() });
  }
  anomalies() { return this.http.get<Anomaly[]>('/v1/anomalies', { headers: this.headers() }); }
  ingestCsv(text: string) {
    return this.http.post<{ inserted: number; updated: number; rejected: number }>('/v1/ingest/csv', text,
      { headers: this.headers().set('Content-Type', 'text/csv') });
  }
}

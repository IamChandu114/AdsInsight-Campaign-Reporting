export interface MetricRow {
  key: string; impressions: number; clicks: number; cost: number; conversions: number;
  conversion_value: number; ctr: number | null; cpc: number | null; cpa: number | null; roas: number | null;
}
export interface Anomaly {
  campaign_id: string; date: string; metric: string; value: number; z: number; direction: 'spike' | 'drop';
}

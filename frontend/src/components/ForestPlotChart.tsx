import type { SiteRow, SiteCompareData } from '../api/studyDetails';
import React, { useRef } from 'react';
import ReactECharts from '../lib/charts';
import type { DefaultLabelFormatterCallbackParams, EChartsOption } from 'echarts';
import { Card, Table, Tag, Typography, Alert, Empty } from 'antd';
import { ExclamationCircleOutlined } from '@ant-design/icons';
import { useChartTheme } from '../hooks/useChartTheme';
import { ChartExportButton } from './ChartExport';

const { Text } = Typography;





interface ForestPlotProps {
  data?: SiteCompareData | null;
  loading?: boolean;
}

function asPct(value: number | null | undefined, asProportion: boolean): number | null {
  if (value == null || Number.isNaN(value)) return null;
  const pct = asProportion ? value * 100 : value;
  return Math.round(pct * 10) / 10;
}

function fmtPct(value: number | null | undefined): string {
  return value == null ? '—' : `${value.toFixed(1)}%`;
}

function fmtCi(low: number | null | undefined, high: number | null | undefined): string {
  if (low == null && high == null) return '—';
  return `[${low == null ? '—' : low.toFixed(1)}%, ${high == null ? '—' : high.toFixed(1)}%]`;
}

interface RawSiteRow {
  site_id?: string | number;
  site_name?: string;
  patient_count?: number;
  n_subjects?: number;
  teae_rate?: number | null;
  sae_rate?: number | null;
  teae_ci_low?: number | null;
  teae_ci_high?: number | null;
  sae_ci_low?: number | null;
  sae_ci_high?: number | null;
  teae_anomaly?: SiteRow['teae_anomaly'];
  sae_anomaly?: SiteRow['sae_anomaly'];
}

interface RawSiteCompare {
  sites?: RawSiteRow[];
  overall?: { teae_rate?: number | null; sae_rate?: number | null };
  overall_teae_rate?: number | null;
  overall_sae_rate?: number | null;
  overall_teae_std?: number;
}

/** Map API payload (clinical_statistics or legacy) into chart-friendly percentages. */
function normalizeSiteCompare(raw: RawSiteCompare | RawSiteRow[] | null | undefined): SiteCompareData | null {
  if (!raw) return null;
  const sitesRaw = Array.isArray(raw) ? raw : raw.sites;
  if (!sitesRaw?.length) return null;

  const sample = sitesRaw[0];
  const rateSample = sample?.teae_rate ?? sample?.sae_rate;
  const ciSample = sample?.teae_ci_high ?? sample?.sae_ci_high;
  const asProportion =
    (rateSample != null && rateSample <= 1) || (ciSample != null && ciSample <= 1);

  const sites: SiteRow[] = sitesRaw.map((s) => ({
    site_id: String(s.site_id ?? ''),
    site_name: s.site_name ?? `中心 ${s.site_id}`,
    patient_count: s.patient_count ?? s.n_subjects ?? 0,
    teae_rate: asPct(s.teae_rate, asProportion),
    sae_rate: asPct(s.sae_rate, asProportion),
    teae_ci_low: asPct(s.teae_ci_low, asProportion),
    teae_ci_high: asPct(s.teae_ci_high, asProportion),
    sae_ci_low: asPct(s.sae_ci_low, asProportion),
    sae_ci_high: asPct(s.sae_ci_high, asProportion),
    teae_anomaly: s.teae_anomaly,
    sae_anomaly: s.sae_anomaly,
  }));

  const meta: RawSiteCompare = Array.isArray(raw) ? {} : raw;
  const overall = meta.overall ?? {};
  // overall.*_rate from safety_analysis is already percent; site rates may be proportions
  const overallTeae =
    meta.overall_teae_rate != null
      ? asPct(meta.overall_teae_rate, meta.overall_teae_rate <= 1)
      : asPct(overall.teae_rate, false);
  const overallSae =
    meta.overall_sae_rate != null
      ? asPct(meta.overall_sae_rate, meta.overall_sae_rate <= 1)
      : asPct(overall.sae_rate, false);

  return {
    sites,
    overall_teae_rate: overallTeae,
    overall_sae_rate: overallSae,
    overall_teae_std: meta.overall_teae_std ?? 0,
  };
}

const ForestPlotChart: React.FC<ForestPlotProps> = ({ data: raw }) => {
  const { themed, colors } = useChartTheme();
  const chartRef = useRef<ReactECharts>(null);
  const data = normalizeSiteCompare(raw);

  if (!data) {
    return <Empty description="暂无分中心对比数据" />;
  }

  const overallRate = data.overall_teae_rate;
  const overallStd = data.overall_teae_std;

  const sites = data.sites.map((s) => ({
    name: s.site_name,
    rate: s.teae_rate,
    ci_low: s.teae_ci_low,
    ci_high: s.teae_ci_high,
    is_anomaly: s.teae_anomaly?.is_anomaly || false,
    reason: s.teae_anomaly?.reason || '',
    patient_count: s.patient_count,
  }));

  const names = sites.map((s) => s.name).reverse();
  const reversed = [...sites].reverse();
  const numericCeiling = [
    overallRate != null ? overallRate + overallStd * 3 : null,
    ...sites.map((s) => s.ci_high),
    ...sites.map((s) => s.rate),
    10,
  ].filter((v): v is number => v != null && !Number.isNaN(v));
  const xMax = Math.ceil(Math.max(...numericCeiling, 10) / 10) * 10;

  const option: EChartsOption = {
    tooltip: {
      trigger: 'item',
      formatter: (params) => {
        const s = reversed[(params as DefaultLabelFormatterCallbackParams).dataIndex];
        if (!s) return '';
        return `<b>${s.name}</b><br/>
          TEAE发生率: ${fmtPct(s.rate)}<br/>
          95% CI: ${fmtCi(s.ci_low, s.ci_high)}<br/>
          受试者数: ${s.patient_count}${s.is_anomaly ? `<br/><span style="color:${colors.error}">异常</span>` : ''}`;
      },
    },
    grid: { left: 140, right: 72, top: 30, bottom: 30 },
    xAxis: {
      type: 'value',
      name: '发生率 (%)',
      min: 0,
      max: xMax,
    },
    yAxis: {
      type: 'category',
      data: names,
      axisLabel: { width: 120, overflow: 'truncate' },
    },
    series: [
      {
        type: 'custom',
        renderItem: (_params, api) => {
          const yIndex = api.value(3);
          const low = api.coord([api.value(1), yIndex]);
          const high = api.coord([api.value(2), yIndex]);
          const mid = api.coord([api.value(0), yIndex]);
          const anomaly = api.value(4) === 1;
          const rate = api.value(0);
          if (rate == null || Number.isNaN(rate)) {
            return { type: 'group', children: [] };
          }
          return {
            type: 'group',
            children: [
              {
                type: 'line',
                shape: { x1: low[0], y1: low[1], x2: high[0], y2: high[1] },
                style: { stroke: anomaly ? colors.error : colors.primary, lineWidth: 2 },
              },
              {
                type: 'circle',
                shape: { cx: mid[0], cy: mid[1], r: 6 },
                style: { fill: anomaly ? colors.error : colors.primary },
              },
            ],
          };
        },
        encode: { x: [1, 2], y: 3 },
        data: reversed.map((s, idx) => [
          s.rate ?? null,
          s.ci_low ?? s.rate ?? 0,
          s.ci_high ?? s.rate ?? 0,
          idx,
          s.is_anomaly ? 1 : 0,
        ]),
        z: 2,
      },
      ...(overallRate != null
        ? [
            {
              name: '总体发生率',
              type: 'line' as const,
              data: [],
              markLine: {
                silent: true,
                lineStyle: { type: 'dashed' as const, color: colors.error, width: 2 },
                data: [{ xAxis: overallRate }],
                label: { formatter: `总体 {c}%`, position: 'end' as const },
              },
            },
          ]
        : []),
    ],
  };

  const anomalySites = data.sites.filter(
    (s) => s.teae_anomaly?.is_anomaly || s.sae_anomaly?.is_anomaly
  );

  const columns = [
    {
      title: '中心',
      dataIndex: 'site_name',
      key: 'site_name',
    },
    {
      title: '受试者数',
      dataIndex: 'patient_count',
      key: 'patient_count',
      width: 80,
    },
    {
      title: 'TEAE 发生率',
      dataIndex: 'teae_rate',
      key: 'teae_rate',
      width: 100,
      render: (v: number | null) => <Text strong>{fmtPct(v)}</Text>,
    },
    {
      title: '95% CI',
      key: 'teae_ci',
      width: 160,
      render: (_: unknown, record: SiteRow) => (
        <Text type="secondary">{fmtCi(record.teae_ci_low, record.teae_ci_high)}</Text>
      ),
    },
    {
      title: 'SAE 发生率',
      dataIndex: 'sae_rate',
      key: 'sae_rate',
      width: 100,
      render: (v: number | null) => <Text strong>{fmtPct(v)}</Text>,
    },
    {
      title: '异常标记',
      key: 'anomaly',
      width: 120,
      render: (_: unknown, record: SiteRow) => {
        const teaeA = record.teae_anomaly;
        const saeA = record.sae_anomaly;
        if (teaeA?.is_anomaly) {
          const color = teaeA.reason === 'critical' ? 'red' : 'orange';
          const label = teaeA.reason === 'critical' ? '严重差异' : '差异预警';
          return <Tag color={color}>{label}</Tag>;
        }
        if (saeA?.is_anomaly) {
          const color = saeA.reason === 'critical' ? 'red' : 'orange';
          const label = saeA.reason === 'critical' ? '严重差异' : '差异预警';
          return <Tag color={color}>{label}</Tag>;
        }
        return <Tag color="success">正常</Tag>;
      },
    },
  ];

  return (
    <div>
      <Card
        title="分中心 AE 发生率森林图（点=率，横线=95% CI）"
        size="small"
        className="[border-radius:8px]! mb-4!"
        extra={<ChartExportButton chartRef={chartRef} filename="分中心AE森林图" />}
      >
        <ReactECharts ref={chartRef} option={themed(option)} style={{ height: Math.max(300, data.sites.length * 44 + 60) }} />
      </Card>

      {anomalySites.length > 0 && (
        <Alert
          message={`${anomalySites.length} 个中心存在异常`}
          description="发生率 95% 置信区间不与总体区间重叠，需重点关注"
          type="warning"
          showIcon
          icon={<ExclamationCircleOutlined />}
          className="mb-4!"
        />
      )}

      <Card title="分中心 AE 发生率对比" size="small" className="[border-radius:8px]!">
        <Table
          dataSource={data.sites}
          columns={columns}
          rowKey="site_id"
          pagination={false}
          size="small"
        />
      </Card>
    </div>
  );
};

export default ForestPlotChart;

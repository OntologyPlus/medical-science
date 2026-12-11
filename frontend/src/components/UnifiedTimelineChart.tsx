import { useMemo, useRef } from 'react';
import { Card, Empty, Tag, Typography } from 'antd';
import type { EChartsOption } from 'echarts';
import ReactECharts from '../lib/charts';
import { useChartTheme } from '../hooks/useChartTheme';
import { ChartExportButton } from './ChartExport';

const { Text } = Typography;

export type TimelineEvent = {
  type: string;
  title: string;
  description?: string;
  study_day_start?: number | null;
  study_day_end?: number | null;
  start_date?: string | null;
  is_sae?: boolean;
};

const TYPE_COLOR: Record<string, string> = {
  exposure: '#1677ff',
  dose_adjustment: '#722ed1',
  ae: '#cf1322',
  concomitant: '#d48806',
  lab: '#389e0d',
};

const TYPE_LABEL: Record<string, string> = {
  exposure: '给药',
  dose_adjustment: '剂量调整',
  ae: 'AE',
  concomitant: '合并用药',
  lab: '实验室',
};

const CATEGORIES = ['exposure', 'dose_adjustment', 'ae', 'concomitant', 'lab'];

export default function UnifiedTimelineChart({
  events,
  firstDoseDate,
  note,
}: {
  events: TimelineEvent[];
  firstDoseDate?: string | null;
  note?: string;
}) {
  const { themed, colors } = useChartTheme();
  const chartRef = useRef<ReactECharts>(null);
  const usable = useMemo(
    () => (events || []).filter((e) => e.study_day_start != null),
    [events],
  );

  const option = useMemo((): EChartsOption | null => {
    if (!usable.length) return null;
    const data = usable.map((e) => {
      const start = Number(e.study_day_start);
      const end = e.study_day_end != null ? Number(e.study_day_end) : start;
      const y = CATEGORIES.indexOf(e.type);
      return {
        name: e.title,
        value: [Math.min(start, end), y, Math.max(start, end), e.type, e.description || ''],
        itemStyle: { color: e.is_sae ? colors.error : (TYPE_COLOR[e.type] || colors.primary) },
      };
    });
    const maxDay = Math.max(...data.map((d) => Number(d.value[2])), 1);
    return {
      tooltip: {
        formatter: (params: unknown) => {
          const p = params as { data?: { name?: string; value?: unknown[] } };
          const v = p.data?.value || [];
          return `${p.data?.name || ''}<br/>研究日 D${v[0]}${v[2] !== v[0] ? `–D${v[2]}` : ''}<br/>${v[4] || ''}`;
        },
      },
      grid: { left: 100, right: 24, top: 24, bottom: 40 },
      xAxis: {
        type: 'value',
        name: '研究日（首剂=D1）',
        min: Math.min(1, ...data.map((d) => Number(d.value[0]))),
        max: maxDay + 1,
      },
      yAxis: {
        type: 'category',
        data: CATEGORIES.map((c) => TYPE_LABEL[c]),
      },
      series: [{
        type: 'custom',
        renderItem: (_params, api) => {
          const categoryIndex = api.value(1) as number;
          const start = api.coord([api.value(0) as number, categoryIndex]);
          const end = api.coord([api.value(2) as number, categoryIndex]);
          const height = 14;
          return {
            type: 'rect',
            shape: {
              x: start[0],
              y: start[1] - height / 2,
              width: Math.max(end[0] - start[0], 4),
              height,
            },
            style: api.style(),
          };
        },
        encode: { x: [0, 2], y: 1 },
        data,
      }],
    };
  }, [usable, colors]);

  if (!events?.length) return <Empty description="暂无时间轴事件" />;
  if (!usable.length) {
    return <AlertLike message="有事件但缺少可计算的研究日（需实际首剂日期且日期精度到天）" />;
  }

  return (
    <Card
      title="统一时间轴"
      size="small"
      extra={<ChartExportButton chartRef={chartRef} filename="unified-timeline" />}
    >
      <div className="mb-2!">
        {CATEGORIES.map((c) => <Tag key={c} color={TYPE_COLOR[c]}>{TYPE_LABEL[c]}</Tag>)}
        {firstDoseDate && <Text type="secondary" className="ml-2!">首剂 {String(firstDoseDate).slice(0, 10)}</Text>}
      </div>
      {note && <Text type="secondary" className="block! mb-2!">{note}</Text>}
      {option && <ReactECharts ref={chartRef} option={themed(option)} className="[height:320px]!" />}
    </Card>
  );
}

function AlertLike({ message }: { message: string }) {
  return <Card size="small"><Text type="secondary">{message}</Text></Card>;
}

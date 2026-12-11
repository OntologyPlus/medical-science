import React, { useMemo } from 'react';
import ReactECharts from '../lib/charts';
import { Card, Typography, Space, Tag, Empty, Timeline as AntTimeline } from 'antd';
import { CalendarOutlined } from '@ant-design/icons';
import type { DefaultLabelFormatterCallbackParams, TooltipComponentFormatterCallbackParams } from 'echarts';
import type { TimelineEvent } from '../api/types';
import { useChartTheme } from '../hooks/useChartTheme';

const { Text, Title } = Typography;

interface TimelineViewProps {
  events: TimelineEvent[];
  loading?: boolean;
}

const eventTypeColors: Record<string, string> = {
  milestone: '#52c41a',
  regulatory: '#1890ff',
  safety: '#ff4d4f',
  trial: '#722ed1',
  publication: '#faad14',
  default: '#8c8c8c',
};

const eventTypeLabels: Record<string, string> = {
  milestone: '里程碑',
  regulatory: '监管',
  safety: '安全性',
  trial: '临床试验',
  publication: '发表',
};

const TimelineView: React.FC<TimelineViewProps> = ({ events, loading = false }) => {
  const { themed, colors } = useChartTheme();

  const isUpcoming = (dateStr: string): boolean => {
    const date = new Date(dateStr);
    const now = new Date();
    const diff = date.getTime() - now.getTime();
    const days = diff / (1000 * 60 * 60 * 24);
    return days > 0 && days <= 30;
  };

  const sortedEvents = useMemo(() => {
    return [...events].sort(
      (a, b) => new Date(a.date).getTime() - new Date(b.date).getTime()
    );
  }, [events]);

  const echartOption = useMemo(() => {
    if (events.length === 0) return null;

    const data = sortedEvents.map((event, index) => ({
      name: event.title,
      value: [index, event.date],
      itemStyle: {
        color: eventTypeColors[event.event_type] || eventTypeColors.default,
        borderColor: isUpcoming(event.date) ? '#faad14' : 'transparent',
        borderWidth: isUpcoming(event.date) ? 3 : 0,
      },
      event,
    }));

    return {
      tooltip: {
        trigger: 'item' as const,
        formatter: (params: TooltipComponentFormatterCallbackParams) => {
          const event = ((params as DefaultLabelFormatterCallbackParams).data as { event?: TimelineEvent } | undefined)?.event;
          if (!event) return '';
          return `
            <div style="max-width: 250px;">
              <strong>${event.title}</strong><br/>
              <span style="color: #888;">${event.date}</span><br/>
              ${event.description}
            </div>
          `;
        },
      },
      grid: {
        left: 60,
        right: 40,
        top: 40,
        bottom: 40,
      },
      xAxis: {
        type: 'category' as const,
        data: sortedEvents.map((e) => e.date),
        axisLabel: {
          formatter: (value: string) => value.slice(0, 10),
          rotate: 30,
        },
        splitLine: {
          show: true,
          lineStyle: { type: 'dashed' as const },
        },
      },
      yAxis: {
        type: 'category' as const,
        data: ['事件'],
        show: false,
      },
      series: [
        {
          type: 'scatter' as const,
          data,
          symbolSize: 20,
          label: {
            show: true,
            formatter: (params: DefaultLabelFormatterCallbackParams) => (params.data as { name?: string } | undefined)?.name || '',
            position: 'top' as const,
            fontSize: 11,
          },
          emphasis: {
            itemStyle: {
              shadowBlur: 10,
              shadowColor: 'rgba(0,0,0,0.3)',
            },
          },
        },
        {
          type: 'line' as const,
          data: data.map((d) => d.value[0]),
          smooth: true,
          lineStyle: {
            color: colors.border,
            width: 2,
            type: 'dashed' as const,
          },
          symbol: 'none',
          z: -1,
        },
      ],
    };
  }, [events, sortedEvents, colors.border]);

  if (events.length === 0 && !loading) {
    return <Empty description="暂无时间线数据" />;
  }

  return (
    <div>
      <div className="mb-3!">
        <Space>
          <CalendarOutlined />
          <Title level={5} className="m-0!">项目时间线</Title>
        </Space>
      </div>

      {/* 图例 */}
      <div className="mb-2! flex! flex-wrap! gap-2!">
        {Object.entries(eventTypeLabels).map(([key, label]) => (
          <Tag key={key} color={eventTypeColors[key]}>
            {label}
          </Tag>
        ))}
        <Tag color="gold" bordered={false}>★ 30天内即将发生</Tag>
      </div>

      {/* ECharts 可视化 */}
      <Card size="small" className="[border-radius:8px]! mb-4!">
        {echartOption ? (
          <ReactECharts
            option={themed(echartOption)}
            className="[height:250px]!"
            opts={{ renderer: 'canvas' }}
          />
        ) : (
          <Empty description="暂无数据" />
        )}
      </Card>

      {/* Ant Design 时间线列表 */}
      <Card size="small" className="[border-radius:8px]!">
        <AntTimeline
          items={sortedEvents.map((event) => ({
            color: eventTypeColors[event.event_type] || eventTypeColors.default,
            children: (
              <div>
                <Space>
                  <Text strong>{event.title}</Text>
                  <Tag color={eventTypeColors[event.event_type] || 'default'}>
                    {eventTypeLabels[event.event_type] || event.event_type}
                  </Tag>
                  {isUpcoming(event.date) && <Tag color="gold">即将发生</Tag>}
                </Space>
                <Text type="secondary" className="block! text-xs!">
                  {event.date}
                </Text>
                <Text type="secondary">{event.description}</Text>
              </div>
            ),
          }))}
        />
      </Card>
    </div>
  );
};

export default TimelineView;

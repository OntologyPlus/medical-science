import { useMemo, useRef, useState } from 'react';
import { Alert, Button, Card, Select, Space, Spin, Typography } from 'antd';
import { ExclamationCircleOutlined } from '@ant-design/icons';
import ReactECharts from '../../lib/charts';
import type { EChartsOption } from 'echarts';
import { useQuery } from '@tanstack/react-query';
import * as api from '../../api/monitoring';
import { useChartTheme } from '../../hooks/useChartTheme';
import { ChartExportButton } from '../../components/ChartExport';
import type { SubjectSelection } from './useStudyWorkspace';
import { valueColor } from './chartColors';

const { Text } = Typography;
import PopulationEfficacyChart from '../../components/EfficacyPopulationChart';
import GroupCompareChart from '../../components/GroupCompareChart';
import EfficacyAlertList from '../../components/EfficacyAlertList';

export type EfficacySubTab = 'subject' | 'population' | 'group' | 'alerts';
type Props = SubjectSelection & { efficacySubTab: EfficacySubTab; setEfficacySubTab: (tab: EfficacySubTab) => void; studyBlindStatus: 'blinded' | 'unblinded' };

export default function EfficacyTab({ studyId, active, subjects, selectedSubject, setSelectedSubject, efficacySubTab, setEfficacySubTab, studyBlindStatus }: Props) {
  const { themed, colors } = useChartTheme();
  const [metric, setSelectedMetric] = useState<string>();
  const [popChartType, setPopChartType] = useState<'line' | 'boxplot'>('line');
  const efficacyChartRef = useRef<ReactECharts>(null);
  const { data: metricOptions = [] } = useQuery({
    queryKey: ['study', studyId, 'endpoints'], queryFn: () => api.listEfficacyEndpoints(studyId), enabled: active,
  });
  const selectedMetric = metric ?? metricOptions[0]?.value ?? '';
  const { data: efficacyData, isFetching: efficacyLoading } = useQuery({
    queryKey: ['study', studyId, 'efficacy', selectedSubject, selectedMetric],
    queryFn: () => api.getEfficacySubject(studyId, selectedSubject, selectedMetric),
    enabled: active && efficacySubTab === 'subject' && !!selectedSubject && !!selectedMetric,
  });
  const { data: populationEfficacyData = null, isFetching: populationEfficacyLoading } = useQuery({
    queryKey: ['study', studyId, 'population', selectedMetric], queryFn: () => api.getPopulationEfficacy(studyId, selectedMetric),
    enabled: active && efficacySubTab === 'population' && !!selectedMetric,
  });
  const { data: groupCompareData = null, isFetching: groupCompareLoading } = useQuery({
    queryKey: ['study', studyId, 'groups', selectedMetric], queryFn: () => api.getGroupCompareEfficacy(studyId, selectedMetric),
    enabled: active && efficacySubTab === 'group' && !!selectedMetric,
  });
  const { data: efficacyAlertsData = [], isFetching: efficacyAlertsLoading } = useQuery({
    queryKey: ['study', studyId, 'efficacy-alerts'], queryFn: () => api.getEfficacyAlerts(studyId),
    enabled: active && (efficacySubTab === 'population' || efficacySubTab === 'alerts'),
  });
  const efficacyOption = useMemo((): EChartsOption | null => {
    if (!efficacyData || efficacyData.data.length === 0) return null;
    const { data, unit, metric } = efficacyData;
    return {
      tooltip: {
        trigger: 'axis',
        renderMode: 'richText',
        formatter: params => {
          const p = Array.isArray(params) ? params[0] : params;
          const item = data[p.dataIndex];
          return `${item.visit}\n${metric}：${item.value} ${unit}\n参考范围：${item.lower_normal ?? '—'} - ${item.upper_normal ?? '—'} ${unit}`;
        },
      },
      legend: { data: ['检测值', '正常下限', '正常上限'] },
      grid: { left: 60, right: 40, top: 40, bottom: 40 },
      xAxis: {
        type: 'category',
        data: data.map((d) => d.visit),
        axisLabel: { rotate: 30 },
      },
      yAxis: {
        type: 'value',
        name: unit,
      },
      series: [
        {
          name: '检测值',
          type: 'line',
          data: data.map((d) => ({
            value: d.value,
            itemStyle: {
              color: valueColor(colors, d.value, d.lower_normal, d.upper_normal),
            },
          })),
          smooth: true,
          symbolSize: 8,
          lineStyle: { width: 3 },
        },
      ],
    };
  }, [efficacyData, colors]);
  return (
  <div>
    <Alert
      type="info"
      showIcon
      className="mb-3!"
      message="打开本页即显示折线图"
      description="指标来自已导入的疗效终点（如 PASI评分）。群体图可切换箱线；卡片右上角可导出 PNG。"
    />
    <div className="mb-4!">
      <Space>
        <Button
          type={efficacySubTab === 'subject' ? 'primary' : 'default'}
          onClick={() => setEfficacySubTab('subject')}
          size="small"
        >
          受试者疗效
        </Button>
        <Button
          type={efficacySubTab === 'population' ? 'primary' : 'default'}
          onClick={() => setEfficacySubTab('population')}
          size="small"
        >
          群体疗效
        </Button>
        <Button
          type={efficacySubTab === 'group' ? 'primary' : 'default'}
          onClick={() => setEfficacySubTab('group')}
          size="small"
        >
          分组对比
        </Button>
        <Button
          type={efficacySubTab === 'alerts' ? 'primary' : 'default'}
          onClick={() => setEfficacySubTab('alerts')}
          size="small"
          danger={efficacyAlertsData.length > 0}
        >
          异常预警 {efficacyAlertsData.length > 0 && `(${efficacyAlertsData.length})`}
        </Button>
      </Space>
    </div>

    {/* Subject-level tab */}
    {efficacySubTab === 'subject' && (
      <div>
        <div className="mb-4! flex! gap-3! items-center! flex-wrap!">
          <Text strong>受试者:</Text>
          <Select
            className="[width:180px]!"
            value={selectedSubject}
            onChange={(v) => { setSelectedSubject(v); }}
            options={subjects.map((s) => ({ value: s.subject_id, label: s.subject_number || `受试者 ${s.subject_id}` }))}
          />
          <Text strong>指标:</Text>
          <Select
            className="[width:200px]!"
            value={selectedMetric || undefined}
            placeholder="选择疗效指标"
            onChange={(v) => { setSelectedMetric(v); }}
            options={metricOptions}
          />
        </div>

        <Card
          title={`${selectedMetric || '疗效'} 随访视变化`}
          size="small"
          className="[border-radius:8px]! mb-4!"
          extra={<ChartExportButton chartRef={efficacyChartRef} filename={`个例疗效_${selectedMetric}`} />}
        >
          <Spin spinning={efficacyLoading}>
            {efficacyOption ? (
              <ReactECharts ref={efficacyChartRef} option={themed(efficacyOption)} className="[height:320px]!" />
            ) : (
              <div className="[height:320px]! flex! items-center! justify-center!">
                <Text type="secondary">{metricOptions.length === 0 ? '该研究尚无疗效终点数据，请先导入 Listing' : '正在加载折线图…'}</Text>
              </div>
            )}
          </Spin>
        </Card>

        {efficacyData && efficacyData.data.length > 0 && (
          <Card title="异常预警" size="small" className="[border-radius:8px]!">
            {efficacyData.data
              .filter((d) => valueColor(colors, d.value, d.lower_normal, d.upper_normal) === colors.error)
              .map((d, i) => (
                <div key={i} className="flex! items-center! gap-2! [padding:4px_0]!">
                  <ExclamationCircleOutlined className="[color:var(--aikg-error)]!" />
                  <Text>{d.visit}: 值 {d.value} 超出正常范围 ({d.lower_normal} - {d.upper_normal})</Text>
                </div>
              ))}
            {efficacyData.data.filter((d) => valueColor(colors, d.value, d.lower_normal, d.upper_normal) === colors.error).length === 0 && (
              <Text type="secondary">暂无异常预警</Text>
            )}
          </Card>
        )}
      </div>
    )}

    {/* Population-level tab */}
    {efficacySubTab === 'population' && (
      <div>
        <div className="mb-4! flex! gap-3! items-center!">
          <Text strong>指标:</Text>
          <Select
            className="[width:200px]!"
            value={selectedMetric || undefined}
            placeholder="选择疗效指标"
            onChange={(v) => { setSelectedMetric(v); }}
            options={metricOptions}
          />
        </div>
        <PopulationEfficacyChart
          data={populationEfficacyData}
          loading={populationEfficacyLoading}
          endpointName={metricOptions.find(m => m.value === selectedMetric)?.label || selectedMetric}
          chartType={popChartType}
          onChartTypeChange={setPopChartType}
        />
        {efficacyAlertsData.length > 0 && (
          <div className="mt-4!">
            <EfficacyAlertList alerts={efficacyAlertsData} loading={false} />
          </div>
        )}
      </div>
    )}

    {/* Group compare tab */}
    {efficacySubTab === 'group' && (
      <div>
        {(groupCompareData?.visibility === 'pooled_only' || (studyBlindStatus === 'blinded' && !groupCompareData?.unblind_authorized)) && (
          <Alert
            type="warning"
            showIcon
            className="mb-4!"
            message="分组结果不可见"
            description={groupCompareData?.visibility_note
              || '当前角色仅可查看合并描述性统计；分组结果与组间 p 值未返回。'}
          />
        )}
        {groupCompareData?.inferential_note && (
          <Alert className="mb-4!" type="info" showIcon message={groupCompareData.inferential_note} />
        )}
        <GroupCompareChart
          data={groupCompareData}
          loading={groupCompareLoading}
          blindStatus={groupCompareData?.blinded ? 'blinded' : 'unblinded'}
        />
      </div>
    )}

    {/* Alerts tab */}
    {efficacySubTab === 'alerts' && (
      <EfficacyAlertList alerts={efficacyAlertsData} loading={efficacyAlertsLoading} />
    )}
  </div>
  );
}

import { useMemo, useRef, useState } from 'react';
import { Alert, App, Button, Card, Empty, List, Select, Table, Tag, Spin, Typography } from 'antd';
import ReactECharts from '../../lib/charts';
import type { EChartsOption, LineSeriesOption } from 'echarts';
import { useQuery } from '@tanstack/react-query';
import * as api from '../../api/monitoring';
import { useChartTheme } from '../../hooks/useChartTheme';
import { ChartExportButton } from '../../components/ChartExport';
import type { SubjectSelection } from './useStudyWorkspace';
import { valueColor } from './chartColors';

const { Text } = Typography;

export default function LabTab({ studyId, active, subjects, selectedSubject, setSelectedSubject }: SubjectSelection) {
  const { message, modal } = App.useApp();
  const { themed, colors } = useChartTheme();
  const labChartRef = useRef<ReactECharts>(null);
  const [test, setSelectedLabTest] = useState<string>();
  const { data: labTestOptions = [] } = useQuery({
    queryKey: ['study', studyId, 'lab-test-names'], queryFn: () => api.listLabTestNames(studyId), enabled: active,
  });
  const selectedLabTest = test ?? labTestOptions[0]?.value ?? '';
  const { data: labData, isFetching: labLoading } = useQuery({
    queryKey: ['study', studyId, 'lab', selectedSubject, selectedLabTest],
    queryFn: () => api.getLabTests(studyId, selectedSubject, selectedLabTest || undefined),
    enabled: active && !!selectedSubject,
  });
  const { data: labPopulation } = useQuery({
    queryKey: ['study', studyId, 'lab-population', selectedLabTest],
    queryFn: () => api.getLabPopulation(studyId, selectedLabTest), enabled: active && !!selectedSubject && !!selectedLabTest,
  });

  const labOption = useMemo((): EChartsOption | null => {
    const labs = labData ?? [];
    if (labs.length === 0) return null;
    const series: LineSeriesOption[] = [];
    labs.forEach((lab, idx) => {
      if (lab.data.length === 0) return;
      series.push({
        name: `${lab.test_name} (${lab.subject_id || '全部'})`,
        type: 'line',
        data: lab.data.map((d) => ({
          value: d.value,
          itemStyle: { color: valueColor(colors, d.value, d.lower_normal, d.upper_normal) },
        })),
        smooth: true,
        symbolSize: 6,
        lineStyle: { color: colors.series[idx % colors.series.length], width: 2 },
      });
      if (lab.data[0]?.lower_normal !== undefined) {
        series.push({
          name: `${lab.test_name} 正常下限`,
          type: 'line',
          data: lab.data.map((d) => d.lower_normal),
          lineStyle: { type: 'dashed', color: colors.success, width: 1 },
          symbol: 'none',
        });
        series.push({
          name: `${lab.test_name} 正常上限`,
          type: 'line',
          data: lab.data.map((d) => d.upper_normal),
          lineStyle: { type: 'dashed', color: colors.error, width: 1 },
          symbol: 'none',
        });
      }
    });
    const visits = labs[0]?.data.map((d) => d.visit) || [];
    return {
      tooltip: { trigger: 'axis' },
      legend: { data: series.flatMap(item => typeof item.name === 'string' ? [item.name] : []), top: 0 },
      grid: { left: 60, right: 40, top: 50, bottom: 50 },
      xAxis: { type: 'category', data: visits, axisLabel: { rotate: 30 } },
      yAxis: { type: 'value' },
      series,
    };
  }, [labData, colors]);
  return (
  <div>
    <div className="mb-4! flex! gap-3! items-center! flex-wrap!">
      <Text strong>受试者:</Text>
      <Select
        className="[width:180px]!"
        value={selectedSubject}
        onChange={(v) => { setSelectedSubject(v); }}
        options={subjects.map((s) => ({ value: s.subject_id, label: s.subject_number || `受试者 ${s.subject_id}` }))}
      />
      <Text strong>检验项目:</Text>
      <Select
        className="[width:220px]!"
        value={selectedLabTest || undefined}
        onChange={(v) => { setSelectedLabTest(v); }}
        options={labTestOptions}
        allowClear
        placeholder="全部项目"
      />
    </div>

    <Spin spinning={labLoading}>
      <Card
        title="实验室检查趋势（含参考范围）"
        size="small"
        className="[border-radius:8px]! mb-4!"
        extra={<ChartExportButton chartRef={labChartRef} filename="实验室趋势" />}
      >
        {labOption ? (
          <ReactECharts ref={labChartRef} option={themed(labOption)} className="[height:340px]!" />
        ) : (
          <div className="[height:340px]! flex! items-center! justify-center!">
            <Text type="secondary">{labTestOptions.length === 0 ? '暂无实验室数据' : '正在加载…'}</Text>
          </div>
        )}
      </Card>

      {labPopulation && (
        <Card title={`${labPopulation.test_name} 群体/分中心`} size="small" className="[border-radius:8px]! mb-4!">
          <Table
            size="small"
            pagination={false}
            rowKey="visit"
            dataSource={labPopulation.visits || []}
            columns={[
              { title: '访视', dataIndex: 'visit' },
              { title: 'n', dataIndex: 'n', width: 60 },
              { title: '均值', dataIndex: 'mean', width: 80 },
              { title: '中位数', dataIndex: 'median', width: 80 },
              { title: '异常率%', dataIndex: 'abnormal_rate', width: 90 },
            ]}
            className="mb-3!"
          />
          <Table
            size="small"
            pagination={false}
            rowKey="site_id"
            dataSource={labPopulation.by_site || []}
            columns={[
              { title: '中心', dataIndex: 'site_name' },
              { title: '记录数', dataIndex: 'n', width: 80 },
              { title: '异常率%', dataIndex: 'abnormal_rate', width: 90 },
              { title: 'CS率%', dataIndex: 'cs_rate', width: 80 },
            ]}
          />
        </Card>
      )}

      {/* CTCAE Grade 计算结果 */}
      {selectedSubject && selectedLabTest && (
        <Card title="CTCAE Grade 评估" size="small" className="[border-radius:8px]! mb-4!">
          <Button
            size="small"
            onClick={() => {
              api.getLabAnomalies(studyId!)
                .then((data) => {
                  if (Array.isArray(data) && data.length > 0) {
                    message.info(`发现 ${data.length} 条实验室异常`);
                  } else {
                    message.success('未发现实验室异常');
                  }
                })
                .catch(() => message.error('加载异常检测失败'));
            }}
          >
            异常检测
          </Button>
          <Button
            size="small"
            className="ml-2!"
            onClick={() => {
              api.getMissingAEReport(studyId!, Number(selectedSubject))
                .then((data) => {
                  if (Array.isArray(data) && data.length > 0) {
                    modal.warning({
                      title: '漏报 AE 风险提示',
                      content: (
                        <List
                          dataSource={data}
                          renderItem={(item) => (
                            <List.Item>
                              <Alert
                                message={`${item.test_name}: Grade ${item.grade}`}
                                description={item.message}
                                type="warning"
                                showIcon
                                className="mb-2!"
                              />
                            </List.Item>
                          )}
                        />
                      ),
                      width: 600,
                    });
                  } else {
                    message.success('未发现漏报 AE 风险');
                  }
                })
                .catch(() => message.error('加载漏报风险失败'));
            }}
          >
            漏报 AE 检测
          </Button>
        </Card>
      )}

      <LabSafetyViews studyId={studyId} active={active} onOpenSubject={(id) => setSelectedSubject(String(id))} />
    </Spin>
  </div>
  );
}

function LabSafetyViews({ studyId, active, onOpenSubject }: { studyId: number; active: boolean; onOpenSubject: (id: number) => void }) {
  const { themed, colors } = useChartTheme();
  const shift = useQuery({
    queryKey: ['study', studyId, 'lab-shift'],
    queryFn: () => api.getLabShift(studyId),
    enabled: active,
  });
  const edish = useQuery({
    queryKey: ['study', studyId, 'lab-edish'],
    queryFn: () => api.getLabEdish(studyId),
    enabled: active,
  });
  const edishOption = useMemo((): EChartsOption | null => {
    const points = edish.data?.points || [];
    if (!points.length) return null;
    return {
      tooltip: {
        trigger: 'item',
        formatter: (p: unknown) => {
          const d = (p as { data?: { subject_number?: string; value?: number[] } }).data;
          return `${d?.subject_number}<br/>Amino ×ULN: ${d?.value?.[0]}<br/>TBili ×ULN: ${d?.value?.[1]}`;
        },
      },
      grid: { left: 60, right: 24, top: 24, bottom: 48 },
      xAxis: { type: 'value', name: 'ALT/AST 峰值 ×ULN', min: 0 },
      yAxis: { type: 'value', name: 'TBili 峰值 ×ULN', min: 0 },
      series: [{
        type: 'scatter',
        symbolSize: 12,
        data: points.map((p) => ({
          value: [p.aminotransferase_xuln, p.tbili_xuln],
          subject_number: p.subject_number,
          subject_id: p.subject_id,
          itemStyle: { color: p.possible_hys_law ? colors.error : colors.primary },
        })),
        markLine: {
          symbol: 'none',
          data: [
            { xAxis: 3, lineStyle: { type: 'dashed', color: colors.warning } },
            { yAxis: 2, lineStyle: { type: 'dashed', color: colors.warning } },
          ],
        },
      }],
    };
  }, [edish.data, colors]);

  return (
    <>
      <Card title="实验室 Shift 表（基线 → 治疗期最差）" size="small" className="mb-4!" loading={shift.isFetching}>
        {shift.data?.note && <Alert className="mb-2!" type="info" showIcon message={shift.data.note} />}
        <Table
          size="small"
          pagination={false}
          rowKey={(r) => String(r.baseline_grade)}
          dataSource={shift.data?.matrix || []}
          columns={[
            { title: '基线 Grade', dataIndex: 'baseline_grade', width: 100 },
            ...(shift.data?.grade_levels || ['0', '1', '2', '3', '4', 'Missing']).map((g) => ({
              title: `→${g}`,
              dataIndex: `to_${g}`,
              width: 70,
            })),
            { title: '合计', dataIndex: 'total', width: 70 },
          ]}
          locale={{ emptyText: '暂无 Shift 数据' }}
        />
      </Card>
      <Card
        title={`eDISH 筛查（疑似 Hy's Law ${edish.data?.counts?.possible_hys_law ?? 0} 例）`}
        size="small"
        className="mb-4!"
        loading={edish.isFetching}
      >
        {edish.data?.note && <Alert className="mb-2!" type="warning" showIcon message={edish.data.note} />}
        {edishOption ? (
          <ReactECharts
            option={themed(edishOption)}
            className="[height:360px]!"
            onEvents={{
              click: (params: { data?: { subject_id?: number } }) => {
                if (params.data?.subject_id) onOpenSubject(params.data.subject_id);
              },
            }}
          />
        ) : <Empty description="暂无足够的肝功 ×ULN 数据" />}
        <Table
          className="mt-3!"
          size="small"
          rowKey="subject_id"
          pagination={{ pageSize: 8 }}
          dataSource={edish.data?.points || []}
          columns={[
            { title: '受试者', dataIndex: 'subject_number', render: (v, r) => <Button type="link" size="small" onClick={() => onOpenSubject(r.subject_id)}>{v}</Button> },
            { title: 'Amino ×ULN', dataIndex: 'aminotransferase_xuln', width: 110 },
            { title: 'TBili ×ULN', dataIndex: 'tbili_xuln', width: 110 },
            { title: '象限', dataIndex: 'quadrant', width: 140 },
            { title: "Hy's Law", dataIndex: 'possible_hys_law', width: 90, render: (v: boolean) => (v ? <Tag color="red">筛出</Tag> : '—') },
          ]}
        />
      </Card>
    </>
  );
}

import React, { useEffect, useState } from 'react';
import { Spin, Empty, Select, Space } from 'antd';
import ReactECharts from '../lib/charts';
import type { DefaultLabelFormatterCallbackParams, EChartsOption, TooltipComponentFormatterCallbackParams } from 'echarts';
import * as ontologyApi from '../api/ontology';
import { useChartTheme } from '../hooks/useChartTheme';

interface ObjectGraphProps {
  objectType: string;
  objectId: number;
  height?: number;
}

const TYPE_COLORS: Record<string, string> = {
  study: '#2563eb',
  drug: '#722ed1',
  subject: '#10b981',
  adverse_event: '#ef4444',
  clinical_trial: '#f59e0b',
  document: '#3b82f6',
  literature: '#8b5cf6',
  wiki_page: '#06b6d4',
  notebook: '#6366f1',
  protocol: '#14b8a6',
  csr: '#f97316',
  user: '#64748b',
};

const TYPE_LABELS: Record<string, string> = {
  study: '临床研究',
  drug: '药物',
  subject: '受试者',
  adverse_event: '不良事件',
  clinical_trial: '临床试验',
  document: '文档',
  literature: '文献',
  wiki_page: 'Wiki',
  notebook: '知识库',
  protocol: '方案',
  csr: 'CSR',
  user: '用户',
};

const ObjectGraph: React.FC<ObjectGraphProps> = ({ objectType, objectId, height = 400 }) => {
  const { themed, colors } = useChartTheme();
  const [links, setLinks] = useState<ontologyApi.LinkInfo[]>([]);
  const [loading, setLoading] = useState(true);
  const [filterType, setFilterType] = useState<string | undefined>(undefined);

  useEffect(() => {
    const fetchLinks = async () => {
      setLoading(true);
      try {
        const data = await ontologyApi.getObjectLinks(objectType, objectId, 'both', filterType);
        setLinks(data);
      } catch {
        setLinks([]);
      } finally {
        setLoading(false);
      }
    };
    fetchLinks();
  }, [objectType, objectId, filterType]);

  if (loading) return <Spin />;
  if (links.length === 0) return <Empty description="暂无关联对象" />;

  const nodeMap = new Map<string, { name: string; type: string; category: number }>();
  const edges: { source: string; target: string; linkType: string }[] = [];

  const centerKey = `${objectType}:${objectId}`;
  nodeMap.set(centerKey, { name: `${TYPE_LABELS[objectType] || objectType} #${objectId}`, type: objectType, category: 0 });

  const categories = [{ name: '中心对象' }];

  links.forEach((link) => {
    const sourceKey = `${link.source_type}:${link.source_id}`;
    const targetKey = `${link.target_type}:${link.target_id}`;

    if (!nodeMap.has(sourceKey)) {
      const catIdx = categories.findIndex((c) => c.name === (TYPE_LABELS[link.source_type] || link.source_type));
      const cat = catIdx >= 0 ? catIdx : categories.push({ name: TYPE_LABELS[link.source_type] || link.source_type }) - 1;
      nodeMap.set(sourceKey, { name: `${TYPE_LABELS[link.source_type] || link.source_type} #${link.source_id}`, type: link.source_type, category: cat });
    }
    if (!nodeMap.has(targetKey)) {
      const catIdx = categories.findIndex((c) => c.name === (TYPE_LABELS[link.target_type] || link.target_type));
      const cat = catIdx >= 0 ? catIdx : categories.push({ name: TYPE_LABELS[link.target_type] || link.target_type }) - 1;
      nodeMap.set(targetKey, { name: `${TYPE_LABELS[link.target_type] || link.target_type} #${link.target_id}`, type: link.target_type, category: cat });
    }

    edges.push({ source: sourceKey, target: targetKey, linkType: link.link_type });
  });

  const nodes = Array.from(nodeMap.entries()).map(([key, val]) => ({
    id: key,
    name: val.name,
    category: val.category,
    symbolSize: key === centerKey ? 50 : 35,
    itemStyle: { color: TYPE_COLORS[val.type] || '#94a3b8' },
    label: { show: true, fontSize: 11 },
  }));

  const option = {
    tooltip: {
      formatter: (rawParams: TooltipComponentFormatterCallbackParams) => {
        const params = rawParams as DefaultLabelFormatterCallbackParams;
        if (params.dataType === 'edge') return (params.data as { linkType?: string }).linkType || '';
        return params.name;
      },
    },
    legend: { data: categories.map((c) => c.name), bottom: 0 },
    series: [{
      type: 'graph' as const,
      layout: 'force',
      data: nodes,
      links: edges.map((e) => ({
        source: e.source,
        target: e.target,
        value: e.linkType,
        lineStyle: { curveness: 0.2 },
        label: { show: true, formatter: e.linkType, fontSize: 10, color: colors.textTertiary },
      })),
      categories,
      roam: true,
      draggable: true,
      force: { repulsion: 200, edgeLength: [80, 150] },
      emphasis: { focus: 'adjacency', lineStyle: { width: 3 } },
    }],
  };

  return (
    <div>
      <Space className="mb-3!">
        <span className="text-sm! [color:var(--aikg-text-tertiary)]!">过滤关系类型：</span>
        <Select
          allowClear
          placeholder="全部"
          className="[width:180px]!"
          value={filterType}
          onChange={setFilterType}
          options={[...new Set(links.map((l) => l.link_type))].map((t) => ({ label: t, value: t }))}
        />
      </Space>
      <ReactECharts option={themed(option as EChartsOption)} style={{ height }} />
    </div>
  );
};

export default ObjectGraph;

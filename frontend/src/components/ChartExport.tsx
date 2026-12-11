import { useCallback, type RefObject } from 'react';
import { Button, Tooltip } from 'antd';
import { DownloadOutlined } from '@ant-design/icons';
import ReactECharts from '../lib/charts';

function exportChartAsPNG(chartRef: RefObject<ReactECharts | null>, filename: string = 'chart') {
  const instance = chartRef.current?.getEchartsInstance();
  if (!instance) return;

  const surfaceColor = getComputedStyle(document.documentElement)
    .getPropertyValue('--aikg-surface-card')
    .trim() || '#ffffff';

  const url = instance.getDataURL({
    type: 'png',
    pixelRatio: 2,
    backgroundColor: surfaceColor,
  });

  const link = document.createElement('a');
  link.download = `${filename}.png`;
  link.href = url;
  link.click();
}

interface ChartExportButtonProps {
  chartRef: RefObject<ReactECharts | null>;
  filename?: string;
}

function ChartExportButton({ chartRef, filename }: ChartExportButtonProps) {
  const handleExport = useCallback(() => {
    exportChartAsPNG(chartRef, filename);
  }, [chartRef, filename]);

  return (
    <Tooltip title="导出为 PNG">
      <Button
        type="text"
        size="small"
        icon={<DownloadOutlined />}
        onClick={handleExport}
        className="[color:var(--aikg-text-tertiary)]!"
      />
    </Tooltip>
  );
}

export { ChartExportButton };

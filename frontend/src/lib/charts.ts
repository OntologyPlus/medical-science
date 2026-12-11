import ReactEChartsCore from 'echarts-for-react/esm/core';
import { use as registerCharts, init, dispose, getInstanceByDom } from 'echarts/core';
import {
  BarChart, BoxplotChart, CustomChart, GraphChart, LineChart, PieChart, ScatterChart,
} from 'echarts/charts';
import {
  AriaComponent, DataZoomComponent, GridComponent, LegendComponent, MarkLineComponent, TitleComponent, TooltipComponent,
} from 'echarts/components';
import { CanvasRenderer } from 'echarts/renderers';

registerCharts([
  BarChart, BoxplotChart, CustomChart, GraphChart, LineChart, PieChart, ScatterChart,
  AriaComponent, DataZoomComponent, GridComponent, LegendComponent, MarkLineComponent, TitleComponent, TooltipComponent,
  CanvasRenderer,
]);

const echarts = { init, dispose, getInstanceByDom };

export default class ReactECharts extends ReactEChartsCore {
  constructor(props: ConstructorParameters<typeof ReactEChartsCore>[0]) {
    super({ ...props, echarts });
  }
}

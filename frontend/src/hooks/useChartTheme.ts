import { useCallback } from 'react';
import type { EChartsOption } from 'echarts';
import { useTheme } from '../theme/themeContext';

export function useChartTheme() {
  const { themeMode, tokens: { colors } } = useTheme();
  const isDark = themeMode === 'dark';

  const themed = useCallback(
    (option: EChartsOption): EChartsOption => {
      const axisTheme = {
        axisLine: { lineStyle: { color: colors.border } },
        axisLabel: { color: colors.textTertiary, fontSize: 11 },
        splitLine: { lineStyle: { color: colors.borderLight, type: 'dashed' as const } },
        nameTextStyle: { color: colors.textSecondary },
      };

      const applyToAxis = (axis: EChartsOption['xAxis'], hideLine = false) => {
        if (!axis) return axis;
        const base = hideLine ? { ...axisTheme, axisLine: { show: false } } : axisTheme;
        if (Array.isArray(axis)) {
          return axis.map((item) => ({ ...base, ...(typeof item === 'object' ? item : {}) }));
        }
        return { ...base, ...(typeof axis === 'object' ? axis : {}) };
      };

      const legend =
        option.legend && typeof option.legend === 'object'
          ? {
              ...option.legend,
              textStyle: {
                color: colors.textSecondary,
                fontSize: 12,
                ...(option.legend as { textStyle?: object }).textStyle,
              },
            }
          : option.legend;

      const tooltip = {
        backgroundColor: colors.overlay,
        borderColor: colors.border,
        textStyle: { color: colors.text },
        extraCssText: 'backdrop-filter: blur(10px); border-radius: 8px;',
      };
      return {
        color: colors.series,
        ...option,
        tooltip: Array.isArray(option.tooltip)
          ? option.tooltip.map(item => ({ ...tooltip, ...item }))
          : { ...tooltip, ...option.tooltip },
        backgroundColor: 'transparent',
        textStyle: {
          color: colors.text,
          ...(typeof option.textStyle === 'object' ? option.textStyle : {}),
        },
        legend,
        xAxis: applyToAxis(option.xAxis),
        yAxis: applyToAxis(option.yAxis as EChartsOption['xAxis'], true) as EChartsOption['yAxis'],
      };
    },
    [colors],
  );

  return { themeMode, isDark, colors, themed };
}

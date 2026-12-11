import type { ThemeConfig } from 'antd';

export const THEME_STORAGE_KEY = 'aikg-theme-mode';

export function readThemeTokens() {
  const styles = getComputedStyle(document.documentElement);
  const css = (name: string) => styles.getPropertyValue(`--aikg-${name}`).trim();
  return {
    colors: {
      text: css('text-primary'),
      textSecondary: css('text-secondary'),
      textTertiary: css('text-tertiary'),
      border: css('border'),
      borderLight: css('border-light'),
      primary: css('primary'),
      success: css('success'),
      warning: css('warning'),
      error: css('error'),
      surface: css('surface-card'),
      overlay: css('surface-overlay'),
      series: Array.from({ length: 8 }, (_, index) => css(`chart-${index + 1}`)),
    },
    ant: {
      colorPrimary: css('primary'),
      colorSuccess: css('success'),
      colorWarning: css('warning'),
      colorError: css('error'),
      colorInfo: css('info'),
      colorText: css('text-primary'),
      colorTextSecondary: css('text-secondary'),
      colorTextTertiary: css('text-tertiary'),
      colorBgLayout: css('bg'),
      colorBgContainer: css('surface-card'),
      colorBgElevated: css('bg-elevated'),
      colorBorder: css('border'),
      colorBorderSecondary: css('border-light'),
      boxShadow: css('shadow-lg'),
      boxShadowSecondary: css('shadow-md'),
      fontFamily: css('font-body'),
      fontSize: parseInt(css('text-base'), 10),
      borderRadius: parseInt(css('radius-md'), 10),
      controlHeight: 36,
      controlHeightSM: 28,
      controlHeightLG: 42,
    } satisfies ThemeConfig['token'],
  };
}

export const componentTheme: ThemeConfig['components'] = {
  Button: { fontWeight: 500, primaryShadow: 'none' },
  Card: { headerFontSize: 15, headerHeight: 46, bodyPadding: 18, bodyPaddingSM: 14 },
  Table: { cellPaddingBlock: 12, cellPaddingInline: 14, cellFontSize: 13 },
  Tabs: { titleFontSize: 14, titleFontSizeLG: 14, horizontalItemGutter: 24 },
  Menu: { itemHeight: 34, itemBorderRadius: 8, iconSize: 16, collapsedIconSize: 18 },
  Modal: { borderRadiusLG: 16 },
};

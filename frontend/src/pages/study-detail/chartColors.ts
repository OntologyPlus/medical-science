type SeverityColors = { primary: string; error: string; warning: string; success: string };

export function valueColor(colors: SeverityColors, value: number, lower?: number, upper?: number) {
  if (lower === undefined || upper === undefined) return colors.primary;
  if (value < lower || value > upper) return colors.error;
  if (value < lower * 1.1 || value > upper * 0.9) return colors.warning;
  return colors.success;
}

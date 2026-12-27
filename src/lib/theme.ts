import { StreamColorScheme } from './types';

export interface ThemeStyleInput {
  style?: Record<string, string | number>;
  theme?: Record<string, unknown>;
  color_scheme?: StreamColorScheme;
}

export function mergeThemeStyle({
  style,
  theme,
  color_scheme = 'auto',
}: ThemeStyleInput): Record<string, string | number> {
  const vars: Record<string, string | number> = {
    '--dash-streams-background': 'var(--bs-body-bg, var(--mantine-color-body, var(--ddk-background, #0f172a)))',
    '--dash-streams-foreground': 'var(--bs-body-color, var(--mantine-color-text, var(--ddk-foreground, #e2e8f0)))',
    '--dash-streams-border': 'var(--bs-border-color, var(--mantine-color-default-border, var(--ddk-border, #334155)))',
    '--dash-streams-accent': 'var(--bs-primary, var(--mantine-primary-color-filled, var(--ddk-accent, #0ea5e9)))',
    border: '1px solid var(--dash-streams-border)',
    borderRadius: 6,
    background: 'var(--dash-streams-background)',
    color: 'var(--dash-streams-foreground)',
    fontFamily: 'monospace',
  };

  if (theme) {
    for (const [key, value] of Object.entries(theme)) {
      if (typeof value === 'string' || typeof value === 'number') {
        vars[`--dash-streams-${key.replace(/_/g, '-')}`] = value;
      }
    }
  }

  if (color_scheme === 'dark') vars.colorScheme = 'dark';
  if (color_scheme === 'light') vars.colorScheme = 'light';
  return { ...vars, ...style };
}

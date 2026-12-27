import { describe, expect, it } from 'vitest';
import { sanitizeAnsi, stripAnsi } from '../src/lib/codecs/ansi';
import {
  getScrollControlLabel,
  getVisibleWindow,
  isTerminalStreamStatus,
} from '../src/lib/components/LogStream.react';
import { mergeThemeStyle } from '../src/lib/theme';

describe('LogStream helpers', () => {
  it('strips ANSI sequences and control characters', () => {
    expect(sanitizeAnsi('\u001b[31merror\u001b[0m')).toBe('error');
    expect(stripAnsi('hello\u0000world')).toBe('helloworld');
  });

  it('calculates a bounded visible window with overscan', () => {
    expect(getVisibleWindow(180, 200, 20, 100)).toEqual({
      start: 4,
      end: 24,
    });
  });

  it('returns an empty window for invalid sizes or empty content', () => {
    expect(getVisibleWindow(0, 0, 20, 10)).toEqual({ start: 0, end: 0 });
    expect(getVisibleWindow(0, 200, 20, 0)).toEqual({ start: 0, end: 0 });
  });

  it('inherits host CSS variables and accepts host overrides', () => {
    const style = mergeThemeStyle({
      style: { height: '50vh', padding: 12 },
      theme: { accent: '#ff6b00', foreground: '#111111' },
      color_scheme: 'light',
    });
    expect(style.background).toContain('var(--dash-streams-background)');
    expect(style['--dash-streams-accent']).toBe('#ff6b00');
    expect(style.height).toBe('50vh');
  });

  it('labels live and paused scroll behavior independently from connection status', () => {
    expect(getScrollControlLabel('streaming', true)).toBe('Scroll: following');
    expect(getScrollControlLabel('streaming', false)).toBe('Scroll: paused');
    expect(getScrollControlLabel('reconnecting', true)).toBe('Scroll: following');
  });

  it('uses a closed scroll control for terminal stream statuses', () => {
    expect(getScrollControlLabel('closed', true)).toBe('Scroll: closed');
    expect(getScrollControlLabel('error', false)).toBe('Scroll: closed');
    expect(isTerminalStreamStatus('closed')).toBe(true);
    expect(isTerminalStreamStatus('error')).toBe(true);
    expect(isTerminalStreamStatus('reconnecting')).toBe(false);
  });
});

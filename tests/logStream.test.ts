import { describe, expect, it } from 'vitest';
import { sanitizeAnsi, stripAnsi } from '../src/lib/codecs/ansi';
import { getVisibleWindow } from '../src/lib/components/LogStream.react';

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
});

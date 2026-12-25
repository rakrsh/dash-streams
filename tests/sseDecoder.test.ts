import { describe, expect, it } from 'vitest';
import { SseFrameDecoder } from '../src/lib/transports/sseDecoder';

describe('SseFrameDecoder', () => {
  it('joins multiline data and parses metadata', () => {
    const decoder = new SseFrameDecoder();
    const frames = decoder.decode('id: 42\r\nretry: 1500\r\ndata: one\r\ndata: two\r\n\r\n');

    expect(frames).toEqual([
      { data: 'one\ntwo', id: '42', event: undefined, retryMs: 1500 },
    ]);
  });

  it('preserves split frame boundaries', () => {
    const decoder = new SseFrameDecoder();
    expect(decoder.decode('id: 7\ndata: hel')).toEqual([]);

    const frames = decoder.decode('lo\n\n');
    expect(frames).toHaveLength(1);
    expect(frames[0]).toMatchObject({ data: 'hello', id: '7' });
  });

  it('ignores comments and malformed retry fields', () => {
    const decoder = new SseFrameDecoder();
    expect(decoder.decode(': keepalive\n\n')).toEqual([]);
    expect(decoder.decode('retry: nope\ndata: ok\n\n')[0]).toMatchObject({ data: 'ok' });
  });
});

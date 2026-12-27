import React, { useEffect, useMemo, useRef, useState } from 'react';
import { RingBuffer } from '../buffer/ringBuffer';
import { NdjsonCodec } from '../codecs/ndjson';
import { FetchSseTransport } from '../transports/fetchSse';
import { OverflowPolicy, StreamEnvelope, StreamStats, StreamStatus, StreamThemeProps } from '../types';
import { sanitizeAnsi } from '../codecs/ansi';
import { mergeThemeStyle } from '../theme';

export interface VisibleWindow {
  start: number;
  end: number;
}

export function getVisibleWindow(
  scrollTop: number,
  viewportHeight: number,
  rowHeight: number,
  itemCount: number
): VisibleWindow {
  if (itemCount === 0 || viewportHeight <= 0 || rowHeight <= 0) {
    return { start: 0, end: 0 };
  }
  const start = Math.max(0, Math.floor(scrollTop / rowHeight) - 5);
  const visibleCount = Math.ceil(viewportHeight / rowHeight);
  return {
    start,
    end: Math.min(itemCount, start + visibleCount + 10),
  };
}

export function getScrollControlLabel(status: StreamStatus, follow: boolean): string {
  if (status === 'closed' || status === 'error') return 'Scroll: closed';
  return follow ? 'Scroll: following' : 'Scroll: paused';
}

export function isTerminalStreamStatus(status: StreamStatus): boolean {
  return status === 'closed' || status === 'error';
}

export interface LogStreamProps extends StreamThemeProps {
  id: string;
  url: string;
  format?: 'text' | 'ansi' | 'ndjson' | 'raw';
  headers?: Record<string, string>;
  max_items?: number;
  max_bytes?: number;
  overflow_policy?: OverflowPolicy;
  paused?: boolean;
  height?: string;
  row_height?: number;
  throttle_ms?: number;
  close_on_done?: boolean;
  setProps?: (props: Partial<LogStreamProps> & { status?: StreamStatus; stats?: StreamStats; last_cursor?: string | null }) => void;
}

export const LogStream: React.FC<LogStreamProps> = ({
  id,
  url,
  format = 'text',
  headers,
  max_items = 5000,
  max_bytes = 10 * 1024 * 1024,
  overflow_policy = 'drop-oldest',
  paused = false,
  height = '400px',
  row_height = 18,
  throttle_ms = 500,
  close_on_done = false,
  className,
  style,
  theme,
  color_scheme = 'auto',
  setProps,
}) => {
  const [lines, setLines] = useState<StreamEnvelope<unknown>[]>([]);
  const [status, setStatus] = useState<StreamStatus>('idle');
  const [filter, setFilter] = useState('');
  const [follow, setFollow] = useState(true);
  const [scrollTop, setScrollTop] = useState(0);
  const [viewportHeight, setViewportHeight] = useState(400);
  const [visibleFrameCount, setVisibleFrameCount] = useState(0);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const transportRef = useRef<FetchSseTransport | null>(null);
  const pausedRef = useRef(paused);
  pausedRef.current = paused;

  useEffect(() => {
    const buffer = new RingBuffer<unknown>({
      maxItems: max_items,
      maxBytes: max_bytes,
      overflowPolicy: overflow_policy,
    });
    const ndjson = new NdjsonCodec();
    const transport = new FetchSseTransport();
    transportRef.current = transport;
    let received = 0;
    let totalBytes = 0;
    let lastCursor: string | null = null;
    let latestStatus: StreamStatus = 'idle';
    let backpressurePaused = false;
    let dirty = false;

    const rafId = { current: 0 };
    const flushUi = () => {
      if (dirty) {
        setLines(buffer.snapshot());
        setVisibleFrameCount(received);
        dirty = false;
      }
      rafId.current = requestAnimationFrame(flushUi);
    };
    rafId.current = requestAnimationFrame(flushUi);

    const statsTimer = window.setInterval(() => {
      setProps?.({
        status: latestStatus,
        last_cursor: lastCursor,
        stats: {
          received,
          dropped: buffer.dropped,
          parseErrors: ndjson.parseErrors,
          bytes: totalBytes,
          buffered: buffer.length,
        },
      });
    }, throttle_ms);

    transport.connect(
      { url, headers, closeOnDone: close_on_done },
      {
        onStatus: (nextStatus) => {
          latestStatus = nextStatus;
          setStatus(nextStatus);
        },
        onChunk: (chunk, cursor) => {
          if (pausedRef.current) return;
          if (cursor) lastCursor = cursor;

          if (format === 'ndjson') {
            const decoded = ndjson.decode(chunk, cursor);
            const complete = decoded.length > 0 ? decoded : ndjson.flush(cursor);
            for (const env of complete) {
              received += 1;
              totalBytes += env.byteSize;
              const accepted = buffer.push(env);
              if (!accepted && overflow_policy === 'pause-upstream') {
                transport.pause();
                backpressurePaused = true;
                latestStatus = 'paused';
                setStatus('paused');
              }
              if (accepted && backpressurePaused &&
                buffer.length < max_items && buffer.bytes < max_bytes) {
                transport.resume();
                backpressurePaused = false;
                latestStatus = 'streaming';
                setStatus('streaming');
              }
              dirty = true;
            }
          } else {
            const env: StreamEnvelope<string> = {
              ts: Date.now(),
              kind: 'log',
              payload: format === 'ansi' ? sanitizeAnsi(chunk) : chunk,
              cursor,
              byteSize: new TextEncoder().encode(chunk).byteLength,
            };
            received += 1;
            totalBytes += env.byteSize;
            const accepted = buffer.push(env);
            if (!accepted && overflow_policy === 'pause-upstream') {
              transport.pause();
              backpressurePaused = true;
              latestStatus = 'paused';
              setStatus('paused');
            }
            if (accepted && backpressurePaused &&
              buffer.length < max_items && buffer.bytes < max_bytes) {
              transport.resume();
              backpressurePaused = false;
              latestStatus = 'streaming';
              setStatus('streaming');
            }
            dirty = true;
          }
        },
      }
    );

    return () => {
      cancelAnimationFrame(rafId.current);
      window.clearInterval(statsTimer);
      transport.close();
      transportRef.current = null;
    };
  }, [url, format, headers, max_items, max_bytes, overflow_policy, throttle_ms, close_on_done]);

  useEffect(() => {
    if (paused) {
      transportRef.current?.pause();
    } else {
      transportRef.current?.resume();
    }
  }, [paused]);

  const visibleLines = useMemo(() => {
    if (!filter) return lines;
    const lower = filter.toLowerCase();
    return lines.filter((item) => JSON.stringify(item.payload).toLowerCase().includes(lower));
  }, [lines, filter]);

  const windowedLines = useMemo(() => {
    const window = getVisibleWindow(scrollTop, viewportHeight, row_height, visibleLines.length);
    return {
      ...window,
      lines: visibleLines.slice(window.start, window.end),
    };
  }, [visibleLines, scrollTop, viewportHeight, row_height]);

  useEffect(() => {
    if (follow && containerRef.current) {
      containerRef.current.scrollTop = containerRef.current.scrollHeight;
    }
  }, [visibleLines, follow]);

  useEffect(() => {
    if (isTerminalStreamStatus(status)) setFollow(false);
  }, [status]);

  useEffect(() => {
    const element = containerRef.current;
    if (!element) return;
    setViewportHeight(element.clientHeight);
  }, [height]);

  return (
    <div
      id={id}
      className={className}
      style={mergeThemeStyle({ style, theme, color_scheme })}
      data-color-scheme={color_scheme}
    >
      <div
        style={{
          display: 'flex',
          gap: 8,
          padding: '6px 10px',
          borderBottom: '1px solid var(--dash-streams-border)',
          alignItems: 'center',
          background: 'color-mix(in srgb, var(--dash-streams-background) 92%, white)',
        }}
      >
        <span
          style={{
            fontSize: 12,
            color: status === 'streaming' ? '#16a34a' : status === 'closed' ? '#64748b' : '#d97706',
            fontWeight: 600,
            minWidth: 72,
          }}
        >
          ● {status}
        </span>
        <input
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          placeholder="Filter logs..."
          style={{
            flex: 1,
            background: 'var(--dash-streams-background)',
            color: 'var(--dash-streams-foreground)',
            border: '1px solid var(--dash-streams-border)',
            borderRadius: 4,
            padding: '2px 6px',
            fontSize: 12,
          }}
        />
        <button
          type="button"
          onClick={() => setFollow((f) => !f)}
          disabled={isTerminalStreamStatus(status)}
          aria-label={getScrollControlLabel(status, follow)}
          style={{
            fontSize: 12,
            background: isTerminalStreamStatus(status)
              ? 'var(--dash-streams-border)'
              : follow
                ? 'var(--dash-streams-accent)'
                : 'var(--dash-streams-border)',
            color: isTerminalStreamStatus(status) ? 'var(--dash-streams-foreground)' : '#fff',
            border: 'none',
            borderRadius: 4,
            padding: '3px 8px',
            cursor: isTerminalStreamStatus(status) ? 'not-allowed' : 'pointer',
            opacity: isTerminalStreamStatus(status) ? 0.72 : 1,
          }}
        >
          {getScrollControlLabel(status, follow)}
        </button>
        <span
          style={{
            fontSize: 11,
            color: 'var(--dash-streams-foreground)',
            opacity: 0.72,
            whiteSpace: 'nowrap',
          }}
        >
          {visibleFrameCount} frames
        </span>
      </div>
      <div
        ref={containerRef}
        onScroll={(e) => {
          const el = e.currentTarget;
          setScrollTop(el.scrollTop);
          setViewportHeight(el.clientHeight);
          const atBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 24;
          if (!atBottom && follow) setFollow(false);
        }}
        style={{ height, overflowY: 'auto', padding: 8, fontSize: 12, lineHeight: 1.5, whiteSpace: 'pre-wrap' }}
      >
        {viewportHeight > 0 && (
          <div style={{ height: visibleLines.length * row_height, position: 'relative' }}>
            <div style={{ position: 'absolute', top: windowedLines.start * row_height, left: 0, right: 0 }}>
              {windowedLines.lines.map((env, idx) => (
                <div
                  key={env.cursor ? `${env.cursor}-${windowedLines.start + idx}` : `line-${windowedLines.start + idx}`}
                  style={{ height: row_height, overflow: 'hidden', textOverflow: 'ellipsis' }}
                >
                  {typeof env.payload === 'string' ? env.payload : JSON.stringify(env.payload)}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default LogStream;

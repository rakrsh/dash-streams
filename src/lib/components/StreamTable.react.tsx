import React, { useEffect, useMemo, useRef, useState } from 'react';
import { RingBuffer } from '../buffer/ringBuffer';
import { CsvCodec } from '../codecs/csv';
import { NdjsonCodec } from '../codecs/ndjson';
import { OverflowPolicy, StreamEnvelope, StreamThemeProps } from '../types';
import { mergeThemeStyle } from '../theme';

export interface StreamTableProps extends StreamThemeProps {
  id: string;
  url: string;
  format?: 'ndjson' | 'csv';
  max_items?: number;
  max_bytes?: number;
  overflow_policy?: OverflowPolicy;
  height?: string;
  throttle_ms?: number;
  close_on_done?: boolean;
  setProps?: (props: Record<string, unknown>) => void;
}

export const StreamTable: React.FC<StreamTableProps> = ({
  id,
  url,
  format = 'ndjson',
  max_items = 5000,
  max_bytes = 10 * 1024 * 1024,
  overflow_policy = 'drop-oldest',
  height = '400px',
  throttle_ms = 500,
  className,
  style,
  theme,
  color_scheme = 'auto',
  setProps,
}) => {
  const [rows, setRows] = useState<StreamEnvelope<unknown>[]>([]);
  const statusRef = useRef('idle');

  useEffect(() => {
    const buffer = new RingBuffer<unknown>({ maxItems: max_items, maxBytes: max_bytes, overflowPolicy: overflow_policy });
    const ndjson = new NdjsonCodec();
    const csv = new CsvCodec();
    const abort = new AbortController();
    const lastCursor: string | null = null;
    let received = 0;
    let dirty = false;

    void (async () => {
      try {
        statusRef.current = 'connecting';
        const response = await fetch(url, { signal: abort.signal });
        if (!response.ok || !response.body) throw new Error(`HTTP ${response.status}`);
        statusRef.current = 'streaming';
        const reader = response.body.getReader();
        const decoder = new TextDecoder();

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          const chunk = decoder.decode(value, { stream: true });
          const envelopes = format === 'ndjson'
            ? ndjson.decode(chunk)
            : csv.decode(chunk).map((row, index) => ({
                ts: Date.now(),
                kind: 'event' as const,
                payload: row,
                cursor: `${lastCursor ?? ''}-${index}`,
                byteSize: new TextEncoder().encode(JSON.stringify(row)).byteLength,
              }));

          for (const envelope of envelopes) {
            received += 1;
            buffer.push(envelope);
            dirty = true;
          }
        }
      } catch {
        if (!abort.signal.aborted) {
          statusRef.current = 'error';
        }
      }
    })();

    let raf = 0;
    const flush = () => {
      if (dirty) {
        setRows(buffer.snapshot());
        dirty = false;
      }
      raf = requestAnimationFrame(flush);
    };
    raf = requestAnimationFrame(flush);

    const timer = window.setInterval(() => {
      setProps?.({
        status: statusRef.current,
        last_cursor: lastCursor,
        stats: {
          received,
          dropped: buffer.dropped,
          parseErrors: ndjson.parseErrors + csv.parseErrors,
          bytes: buffer.bytes,
          buffered: buffer.length,
        },
      });
    }, throttle_ms);

    return () => {
      abort.abort();
      cancelAnimationFrame(raf);
      window.clearInterval(timer);
    };
  }, [url, format, max_items, max_bytes, overflow_policy, throttle_ms]);

  const columns = useMemo(() => {
    const keys = new Set<string>();
    for (const row of rows) {
      if (row.payload && typeof row.payload === 'object') {
        for (const key of Object.keys(row.payload as Record<string, unknown>)) keys.add(key);
      }
    }
    return Array.from(keys);
  }, [rows]);

  return (
    <div
      id={id}
      className={className}
      data-color-scheme={color_scheme}
      style={mergeThemeStyle({ style: { height, overflow: 'auto', ...style }, theme, color_scheme })}
    >
      {rows.length === 0 && (
        <div style={{ padding: 16, color: '#64748b', fontSize: 13 }}>
          Waiting for trace data...
        </div>
      )}
      <table
        style={{
          width: '100%',
          borderCollapse: 'collapse',
          fontFamily: 'monospace',
          fontSize: 12,
          color: 'var(--dash-streams-foreground)',
        }}
      >
        <thead>
          <tr key="trace-table-header">
            {columns.map((column) => (
              <th
                key={column}
                style={{
                  textAlign: 'left',
                  padding: 6,
                  borderBottom: '1px solid var(--dash-streams-border)',
                  background: 'color-mix(in srgb, var(--dash-streams-background) 94%, white)',
                }}
              >
                {column}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={row.cursor ? `${row.cursor}-${index}` : `row-${index}`}>
              {columns.map((column) => (
                <td
                  key={column}
                  style={{ padding: 6, borderTop: '1px solid var(--dash-streams-border)' }}
                >
                  {String((row.payload as Record<string, unknown>)?.[column] ?? '')}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};

export default StreamTable;

import React, { useEffect, useRef } from 'react';
import { StreamThemeProps } from '../types';
import { mergeThemeStyle } from '../theme';

export interface DownloadDescriptor {
  url: string;
  filename: string;
  request_id: string;
  size_bytes?: number;
  mode?: 'auto' | 'stream' | 'native';
}

export function validateFileDownloadDescriptor(
  descriptor: DownloadDescriptor
): DownloadDescriptor {
  if (!descriptor.url) throw new Error('download descriptor url is required');
  if (!descriptor.filename) throw new Error('download descriptor filename is required');
  if (!descriptor.request_id) throw new Error('download descriptor request_id is required');
  if (descriptor.size_bytes !== undefined &&
    (!Number.isInteger(descriptor.size_bytes) || descriptor.size_bytes < 0)) {
    throw new Error('download descriptor size_bytes must be non-negative');
  }
  return descriptor;
}

export interface FileDownloadProps extends StreamThemeProps {
  id: string;
  download: DownloadDescriptor | null;
  mode?: 'auto' | 'stream' | 'native';
  abort_count?: number;
  progress_throttle_ms?: number;
  setProps?: (props: Record<string, unknown>) => void;
}

export const FileDownload: React.FC<FileDownloadProps> = ({
  id,
  download,
  mode = 'auto',
  abort_count = 0,
  progress_throttle_ms = 200,
  className,
  style,
  theme,
  color_scheme = 'auto',
  setProps,
}) => {
  const controllerRef = useRef<AbortController | null>(null);
  const handledRequestRef = useRef<string | null>(null);

  useEffect(() => {
    if (!download) return;
    if (handledRequestRef.current === download.request_id) return;
    handledRequestRef.current = download.request_id;

    const effectiveMode = download.mode ?? mode;
    const selectedMode = effectiveMode === 'auto'
      ? (download.size_bytes && download.size_bytes > 50 * 1024 * 1024 ? 'native' : 'stream')
      : effectiveMode;
    const controller = new AbortController();
    controllerRef.current = controller;

    if (selectedMode === 'native') {
      const anchor = document.createElement('a');
      anchor.href = download.url;
      anchor.download = download.filename;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      setProps?.({ status: 'completed', effective_mode: 'native', progress_bytes: 0,
        total_bytes: download.size_bytes ?? null, speed_bps: 0, error: null });
      return;
    }

    setProps?.({ status: 'pending', effective_mode: 'stream', progress_bytes: 0,
      total_bytes: download.size_bytes ?? null, speed_bps: 0, error: null });

    void (async () => {
      try {
        const response = await fetch(download.url, { signal: controller.signal });
        if (!response.ok) throw new Error(`Download failed with HTTP ${response.status}`);
        if (!response.body) throw new Error('Download response has no readable body');
        setProps?.({ status: 'downloading', effective_mode: 'stream' });

        const reader = response.body.getReader();
        const chunks: Uint8Array[] = [];
        let received = 0;
        const started = performance.now();
        let lastUpdate = 0;

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          chunks.push(value.slice());
          received += value.byteLength;
          const now = performance.now();
          if (now - lastUpdate >= progress_throttle_ms) {
            lastUpdate = now;
            const elapsedSeconds = Math.max((now - started) / 1000, 0.001);
            setProps?.({
              status: 'downloading',
              effective_mode: 'stream',
              progress_bytes: received,
              total_bytes: download.size_bytes ?? null,
              speed_bps: received / elapsedSeconds,
              error: null,
            });
          }
        }

        const blob = new Blob(chunks as BlobPart[]);
        const objectUrl = URL.createObjectURL(blob);
        const anchor = document.createElement('a');
        anchor.href = objectUrl;
        anchor.download = download.filename;
        document.body.appendChild(anchor);
        anchor.click();
        anchor.remove();
        URL.revokeObjectURL(objectUrl);
        setProps?.({
          status: 'completed',
          effective_mode: 'stream',
          progress_bytes: received,
          total_bytes: download.size_bytes ?? received,
          speed_bps: received / Math.max((performance.now() - started) / 1000, 0.001),
          error: null,
        });
      } catch (error) {
        if (controller.signal.aborted) {
          setProps?.({ status: 'aborted', effective_mode: 'stream', error: null });
        } else {
          setProps?.({ status: 'error', effective_mode: 'stream',
            error: error instanceof Error ? error.message : String(error) });
        }
      }
    })();

    return () => controller.abort();
  }, [download, mode, progress_throttle_ms, setProps]);

  useEffect(() => {
    if (abort_count > 0) controllerRef.current?.abort();
  }, [abort_count]);

  return (
    <span
      id={id}
      className={className}
      data-color-scheme={color_scheme}
      style={mergeThemeStyle({ style: { display: 'none', ...style }, theme, color_scheme })}
    />
  );
};

export default FileDownload;

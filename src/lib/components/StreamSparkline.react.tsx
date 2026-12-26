import React, { useEffect, useRef, useState } from 'react';
import { StreamThemeProps } from '../types';
import { mergeThemeStyle } from '../theme';

export interface StreamSparklineProps extends StreamThemeProps {
  id: string;
  url: string;
  max_points?: number;
  height?: number;
  width?: number;
  throttle_ms?: number;
  setProps?: (props: Record<string, unknown>) => void;
}

export const StreamSparkline: React.FC<StreamSparklineProps> = ({
  id,
  url,
  max_points = 500,
  height = 160,
  width = 640,
  throttle_ms = 500,
  className,
  style,
  theme,
  color_scheme = 'auto',
  setProps,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [received, setReceived] = useState(0);
  const receivedRef = useRef(0);
  const pointsRef = useRef<number[]>([]);

  useEffect(() => {
    const abort = new AbortController();
    void (async () => {
      try {
        const response = await fetch(url, { signal: abort.signal });
        if (!response.ok || !response.body) throw new Error(`HTTP ${response.status}`);
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let remainder = '';
        let count = 0;

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          const combined = remainder + decoder.decode(value, { stream: true });
          const lines = combined.split(/\r?\n/);
          remainder = lines.pop() ?? '';
          for (const line of lines) {
            try {
              const payload = JSON.parse(line);
              if (typeof payload.value === 'number') {
                pointsRef.current.push(payload.value);
                if (pointsRef.current.length > max_points) pointsRef.current.shift();
                count += 1;
                receivedRef.current = count;
                setReceived(count);
              }
            } catch {
              // Malformed metric frames are ignored by the bounded view.
            }
          }
        }
      } catch {
        // Status is represented through setProps by the component runtime.
      }
    })();

    const timer = window.setInterval(() => {
      setProps?.({ stats: { received: receivedRef.current, buffered: pointsRef.current.length } });
    }, throttle_ms);

    return () => {
      abort.abort();
      window.clearInterval(timer);
    };
  }, [url, max_points, throttle_ms]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const context = canvas.getContext('2d');
    if (!context) return;
    context.clearRect(0, 0, width, height);
    context.fillStyle =
      typeof theme?.background === 'string' ? theme.background : '#ffffff';
    context.fillRect(0, 0, width, height);
    context.strokeStyle = '#e2e8f0';
    context.lineWidth = 1;
    for (let index = 1; index < 4; index += 1) {
      const y = height * index / 4;
      context.beginPath();
      context.moveTo(0, y);
      context.lineTo(width, y);
      context.stroke();
    }
    const points = pointsRef.current;
    if (points.length < 2) {
      context.fillStyle = '#94a3b8';
      context.font = '12px sans-serif';
      context.fillText('Waiting for metric data...', 12, height / 2);
      return;
    }
    const minimum = Math.min(...points);
    const maximum = Math.max(...points);
    const range = maximum - minimum || 1;
    context.beginPath();
    points.forEach((point, index) => {
      const x = index / (points.length - 1) * width;
      const y = height - ((point - minimum) / range) * height;
      if (index === 0) context.moveTo(x, y);
      else context.lineTo(x, y);
    });
    context.strokeStyle =
      typeof theme?.accent === 'string' ? theme.accent : '#38bdf8';
    context.lineWidth = 2;
    context.stroke();
  }, [received, width, height, theme]);

  return (
    <canvas
      id={id}
      ref={canvasRef}
      width={width}
      height={height}
      className={className}
      data-color-scheme={color_scheme}
      style={mergeThemeStyle({ style: { width, height, ...style }, theme, color_scheme })}
    />
  );
};

export default StreamSparkline;

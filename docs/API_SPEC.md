# Component API Spec — `dash-streams`

## `StreamClient` (Headless)
| Prop | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `id` | `string` | required | Dash component ID |
| `url` | `string` | required | Stream endpoint URL |
| `transport` | `'sse' \| 'websocket' \| 'fetch' \| 'polling'` | `'sse'` | Transport protocol |
| `format` | `'text' \| 'ansi' \| 'ndjson' \| 'raw'` | `'text'` | Payload codec |
| `headers` | `Record<string, string>` | `{}` | Auth/custom headers (used by `fetch`/`sse`) |
| `max_items` | `number` | `5000` | Max envelopes retained in ring buffer |
| `max_bytes` | `number` | `10485760` | Max approximate byte budget (10 MB) |
| `overflow_policy` | `'drop-oldest' \| 'sample' \| 'pause-upstream'` | `'drop-oldest'` | Backpressure policy |
| `paused` | `boolean` | `false` | Pause/resume stream ingestion |
| `throttle_ms` | `number` | `500` | Interval for emitting `stats`/`last_cursor` to Dash |
| `status` *(out)* | `StreamStatus` | `'idle'` | Current connection state |
| `stats` *(out)* | `StreamStats` | `{}` | `{ received, dropped, parseErrors, bytes }` |
| `last_cursor` *(out)* | `string \| null` | `null` | Last seen resume token / `Last-Event-ID` |

## `LogStream` (Visual Viewer)
Inherits connection & buffer props from `StreamClient`, plus:
- `height`: CSS height (default `'400px'`)
- `follow`: Auto-scroll to latest (default `true`, pauses when user scrolls up)
- `filter`: Client-side substring/regex filter
- `levelFilter`: Array of severities (e.g. `['INFO', 'WARN', 'ERROR']`)

"""Framework-neutral cursor sources for Redis Streams and file tailing."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional


@dataclass(frozen=True)
class CursorRecord:
    cursor: str
    payload: object


class RedisStreamSource:
    """Minimal Redis Streams reader adapter with an injected Redis client."""

    def __init__(
        self,
        client: object,
        stream: str,
        group: Optional[str] = None,
        consumer: Optional[str] = None,
    ) -> None:
        self.client = client
        self.stream = stream
        self.group = group
        self.consumer = consumer

    def read(self, cursor: str = "0-0", count: int = 100) -> Iterable[CursorRecord]:
        if self.group:
            if not self.consumer:
                raise ValueError("consumer is required when group is configured")
            records = self.client.xreadgroup(  # type: ignore[attr-defined]
                self.group,
                self.consumer,
                {self.stream: cursor},
                count=count,
                block=0,
            )
        else:
            records = self.client.xread(  # type: ignore[attr-defined]
                {self.stream: cursor},
                count=count,
                block=0,
            )

        for _stream, entries in records:
            for entry_id, payload in entries:
                yield CursorRecord(
                    cursor=str(entry_id, "utf-8") if isinstance(entry_id, bytes) else str(entry_id),
                    payload=payload,
                )


class FileTailSource:
    """Cursor-based text file tailer for offset polling."""

    def __init__(self, path: str | Path, poll_interval: float = 1.0) -> None:
        self.path = Path(path)
        self.poll_interval = poll_interval

    def read_from(self, offset: int = 0) -> tuple[list[CursorRecord], int]:
        if not self.path.exists():
            return [], offset

        with self.path.open("rb") as stream:
            stream.seek(offset)
            data = stream.read()
            next_offset = stream.tell()

        records: list[CursorRecord] = []
        for index, line in enumerate(data.splitlines()):
            if not line:
                continue
            records.append(
                CursorRecord(cursor=str(offset + index), payload=line.decode("utf-8", "replace"))
            )
        return records, next_offset

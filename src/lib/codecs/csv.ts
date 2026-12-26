export class CsvCodec {
  private remainder = '';
  public parseErrors = 0;

  decode(chunk: string): Record<string, unknown>[] {
    const combined = this.remainder + chunk;
    const lines = combined.split(/\r?\n/);
    this.remainder = lines.pop() ?? '';
    return this.decodeLines(lines);
  }

  flush(): Record<string, unknown>[] {
    if (!this.remainder) return [];
    const line = this.remainder;
    this.remainder = '';
    return this.decodeLines([line]);
  }

  private decodeLines(lines: string[]): Record<string, unknown>[] {
    return lines
      .filter((line) => line.trim())
      .flatMap((line) => {
        const values = this.parseLine(line);
        if (!values) {
          this.parseErrors += 1;
          return [];
        }
        return [{ row: values.join(','), values }];
      });
  }

  private parseLine(line: string): string[] | null {
    const values: string[] = [];
    let value = '';
    let quoted = false;

    for (let index = 0; index < line.length; index += 1) {
      const char = line[index];
      if (char === '"') {
        if (quoted && line[index + 1] === '"') {
          value += '"';
          index += 1;
        } else {
          quoted = !quoted;
        }
      } else if (char === ',' && !quoted) {
        values.push(value);
        value = '';
      } else {
        value += char;
      }
    }

    if (quoted) return null;
    values.push(value);
    return values;
  }

  reset(): void {
    this.remainder = '';
  }
}

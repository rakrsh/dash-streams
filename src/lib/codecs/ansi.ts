export function stripAnsi(value: string): string {
  let output = '';
  let index = 0;

  while (index < value.length) {
    const code = value.charCodeAt(index);
    if (code === 27) {
      index += 1;
      if (value[index] === '[') {
        index += 1;
        while (index < value.length) {
          const sequenceCode = value.charCodeAt(index);
          index += 1;
          if (sequenceCode >= 64 && sequenceCode <= 126) break;
        }
      } else if (index < value.length) {
        index += 1;
      }
      continue;
    }

    if (
      code === 0 ||
      code === 8 ||
      code === 11 ||
      code === 12 ||
      (code >= 14 && code <= 31) ||
      code === 127
    ) {
      index += 1;
      continue;
    }

    output += value[index];
    index += 1;
  }

  return output;
}

export function sanitizeAnsi(value: string): string {
  return stripAnsi(value);
}

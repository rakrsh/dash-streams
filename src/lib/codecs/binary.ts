export class RawCodec {
  decode(chunk: Uint8Array): Uint8Array {
    return chunk.slice();
  }
}

export class Base64Codec {
  encode(bytes: Uint8Array): string {
    let binary = '';
    for (const byte of bytes) binary += String.fromCharCode(byte);
    return btoa(binary);
  }

  decode(value: string): Uint8Array {
    const binary = atob(value);
    const bytes = new Uint8Array(binary.length);
    for (let index = 0; index < binary.length; index += 1) {
      bytes[index] = binary.charCodeAt(index);
    }
    return bytes;
  }
}

export class LengthPrefixedCodec {
  private remainder = new Uint8Array();

  decode(chunk: Uint8Array): Uint8Array[] {
    const combined = new Uint8Array(this.remainder.length + chunk.length);
    combined.set(this.remainder);
    combined.set(chunk, this.remainder.length);

    const frames: Uint8Array[] = [];
    let offset = 0;
    while (combined.length - offset >= 4) {
      const length = new DataView(combined.buffer, combined.byteOffset + offset, 4)
        .getUint32(0);
      if (combined.length - offset - 4 < length) break;
      frames.push(combined.slice(offset + 4, offset + 4 + length));
      offset += 4 + length;
    }

    this.remainder = combined.slice(offset);
    return frames;
  }

  reset(): void {
    this.remainder = new Uint8Array();
  }

  encode(frame: Uint8Array): Uint8Array {
    const encoded = new Uint8Array(4 + frame.length);
    new DataView(encoded.buffer).setUint32(0, frame.length);
    encoded.set(frame, 4);
    return encoded;
  }
}

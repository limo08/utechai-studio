/**
 * Tolerant JSON parser for the output-schema import editor.
 * Accepts single quotes, comments, trailing commas, unquoted keys and
 * key-only properties such as `"sex"` (treated as an empty string).
 */
export function parseLooseJson(source: string): any {
  const text = String(source ?? '').replace(/^﻿/, '');
  let pos = 0;

  function skipIgnored(): void {
    while (pos < text.length) {
      const ch = text[pos];
      if (/\s/.test(ch)) {
        pos += 1;
        continue;
      }
      if (ch === '/' && text[pos + 1] === '/') {
        pos += 2;
        while (pos < text.length && text[pos] !== '\n' && text[pos] !== '\r') pos += 1;
        continue;
      }
      if (ch === '/' && text[pos + 1] === '*') {
        const end = text.indexOf('*/', pos + 2);
        if (end === -1) throw new Error('unterminated comment');
        pos = end + 2;
        continue;
      }
      break;
    }
  }

  function parseString(): string {
    const quote = text[pos];
    pos += 1;
    let output = '';
    while (pos < text.length) {
      const ch = text[pos];
      pos += 1;
      if (ch === quote) return output;
      if (ch === '\\') {
        if (pos >= text.length) break;
        const next = text[pos];
        pos += 1;
        if (next === 'n') output += '\n';
        else if (next === 'r') output += '\r';
        else if (next === 't') output += '\t';
        else if (next === 'b') output += '\b';
        else if (next === 'f') output += '\f';
        else if (next === 'u') {
          const hex = text.slice(pos, pos + 4);
          if (/^[0-9a-fA-F]{4}$/.test(hex)) {
            output += String.fromCharCode(parseInt(hex, 16));
            pos += 4;
          } else {
            output += 'u';
          }
        } else {
          output += next;
        }
        continue;
      }
      output += ch;
    }
    throw new Error('unterminated string');
  }

  function parseIdentifier(): string {
    const start = pos;
    while (pos < text.length && !/[\s:,{}\[\]]/.test(text[pos])) pos += 1;
    if (pos === start) throw new Error('expected identifier');
    return text.slice(start, pos);
  }

  function parseNumber(): number {
    const match = /^-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?/.exec(text.slice(pos));
    if (!match) throw new Error('invalid number');
    pos += match[0].length;
    return Number(match[0]);
  }

  function parseValue(): any {
    skipIgnored();
    if (pos >= text.length) throw new Error('unexpected end of input');
    const ch = text[pos];
    if (ch === '{') return parseObject();
    if (ch === '[') return parseArray();
    if (ch === '"' || ch === "'") return parseString();
    if (ch === '-' || (ch >= '0' && ch <= '9')) return parseNumber();
    if (text.startsWith('true', pos)) { pos += 4; return true; }
    if (text.startsWith('false', pos)) { pos += 5; return false; }
    if (text.startsWith('null', pos)) { pos += 4; return null; }
    // Bare words are treated as strings (e.g. undefined/empty values).
    const word = parseIdentifier();
    if (word === 'undefined') return '';
    return word;
  }

  function parseObject(): Record<string, any> {
    pos += 1;
    const result: Record<string, any> = {};
    while (pos < text.length) {
      skipIgnored();
      if (pos >= text.length) throw new Error('unterminated object');
      if (text[pos] === '}') {
        pos += 1;
        return result;
      }
      if (text[pos] === ',') {
        pos += 1;
        continue;
      }
      const key = text[pos] === '"' || text[pos] === "'" ? parseString() : parseIdentifier();
      skipIgnored();
      let value: any = '';
      if (text[pos] === ':') {
        pos += 1;
        skipIgnored();
        if (pos < text.length && ![',', '}', ']'].includes(text[pos])) {
          value = parseValue();
        }
      }
      result[key] = value;
      skipIgnored();
      if (text[pos] === ',') {
        pos += 1;
        continue;
      }
      if (text[pos] === '}') {
        pos += 1;
        return result;
      }
      // Missing comma between properties: keep parsing keys leniently.
    }
    throw new Error('unterminated object');
  }

  function parseArray(): any[] {
    pos += 1;
    const result: any[] = [];
    while (pos < text.length) {
      skipIgnored();
      if (pos >= text.length) throw new Error('unterminated array');
      if (text[pos] === ']') {
        pos += 1;
        return result;
      }
      if (text[pos] === ',') {
        pos += 1;
        continue;
      }
      result.push(parseValue());
      skipIgnored();
      if (text[pos] === ',') {
        pos += 1;
        continue;
      }
      if (text[pos] === ']') {
        pos += 1;
        return result;
      }
      // Missing comma between array items: keep parsing leniently.
    }
    throw new Error('unterminated array');
  }

  const value = parseValue();
  skipIgnored();
  if (pos < text.length) throw new Error('unexpected trailing content');
  return value;
}

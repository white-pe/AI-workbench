import { describe, expect, it } from 'vitest';
import {
  drainSseBuffer,
  findSseEventSeparator,
  parseRealtimeEnvelope,
  parseSseEventBlock
} from '@/api/sse';

describe('parseRealtimeEnvelope', () => {
  it('parses valid JSON envelope', () => {
    const raw = JSON.stringify({ type: 'message.created', payload: { id: 'm1' } });
    const env = parseRealtimeEnvelope(raw);
    expect(env?.type).toBe('message.created');
    expect((env?.payload as { id: string }).id).toBe('m1');
  });

  it('returns null for invalid JSON', () => {
    expect(parseRealtimeEnvelope('not-json')).toBeNull();
  });
});

describe('SSE wire parsing (sse-starlette CRLF)', () => {
  it('finds CRLF event separator', () => {
    const wire = 'data: {"type":"pong","payload":null}\r\n\r\n';
    expect(findSseEventSeparator(wire)?.index).toBeGreaterThanOrEqual(0);
    expect(findSseEventSeparator(wire)?.length).toBe(4);
    expect(wire.indexOf('\n\n')).toBe(-1);
  });

  it('parses CRLF-delimited stream.delta events', () => {
    const wire =
      'data: {"type":"message.stream.delta","payload":{"messageId":"m1"}}\r\n\r\n' +
      ': ping\r\n\r\n';
    const seen: string[] = [];
    const rest = drainSseBuffer(wire, (env) => seen.push(env.type));
    expect(seen).toEqual(['message.stream.delta']);
    expect(rest).toBe('');
  });

  it('parseSseEventBlock handles data line after comment', () => {
    const env = parseSseEventBlock('data: {"type":"message.created","payload":{}}');
    expect(env?.type).toBe('message.created');
  });
});

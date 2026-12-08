import { describe, expect, it } from 'vitest'
import { parseFrame, readSse } from '../services/sse'

const stream = (chunks: string[]): ReadableStream<Uint8Array> =>
  new ReadableStream({
    start(c) {
      const enc = new TextEncoder()
      for (const ch of chunks) c.enqueue(enc.encode(ch))
      c.close()
    },
  })

async function collect(chunks: string[]) {
  const out = []
  for await (const f of readSse(stream(chunks))) out.push(f)
  return out
}

const bytes = (s: string) => new TextEncoder().encode(s)

function streamOfBytes(chunks: Uint8Array[]): ReadableStream<Uint8Array> {
  return new ReadableStream({
    start(c) {
      for (const ch of chunks) c.enqueue(ch)
      c.close()
    },
  })
}

async function framesFromBytes(chunks: Uint8Array[]) {
  const out = []
  for await (const f of readSse(streamOfBytes(chunks))) out.push(f)
  return out
}

const split = (data: Uint8Array, cuts: number[]): Uint8Array[] => {
  const pts = [0, ...cuts, data.length]
  return pts.slice(0, -1).map((p, i) => data.slice(p, pts[i + 1]))
}

describe('SSE parser robustness', () => {
  const payload = 'event: delta\ndata: {"text": "satu"}\n\nevent: done\ndata: {"fallback": false}\n\n'

  it('survives one stream split at EVERY byte position', async () => {
    const data = bytes(payload)
    for (let cut = 1; cut < data.length; cut++) {
      const frames = await framesFromBytes(split(data, [cut]))
      expect(frames.map((f) => f.event)).toEqual(['delta', 'done'])
      expect(JSON.parse(frames[0].data)).toEqual({ text: 'satu' })
    }
  })

  it('survives byte-by-byte delivery', async () => {
    const data = bytes(payload)
    const frames = await framesFromBytes(Array.from(data, (b) => Uint8Array.of(b)))
    expect(frames.map((f) => f.event)).toEqual(['delta', 'done'])
  })

  it('processes 50 events delivered in a single chunk', async () => {
    const many = Array.from({ length: 50 }, (_, i) => `event: delta\ndata: {"i": ${i}}\n\n`).join('')
    const frames = await framesFromBytes([bytes(many)])
    expect(frames).toHaveLength(50)
    expect(frames.map((f) => (JSON.parse(f.data) as { i: number }).i)).toEqual(Array.from({ length: 50 }, (_, i) => i))
  })

  it('flushes the last event when the stream ends without a closing blank line', async () => {
    const frames = await framesFromBytes([bytes('event: delta\ndata: {"a": 1}\n\nevent: done\ndata: {"b": 2}')])
    expect(frames.map((f) => f.event)).toEqual(['delta', 'done'])
  })

  it('supports \\r\\n\\r\\n, even when \\r and \\n arrive in different chunks', async () => {
    const data = bytes('event: delta\r\ndata: {"x": 1}\r\n\r\nevent: done\r\ndata: {"y": 2}\r\n\r\n')
    for (let cut = 1; cut < data.length; cut++) {
      const frames = await framesFromBytes(split(data, [cut]))
      expect(frames.map((f) => f.event)).toEqual(['delta', 'done'])
    }
  })

  it('joins multi-line data fields', async () => {
    const frames = await framesFromBytes([bytes('event: delta\ndata: line1\ndata: line2\n\n')])
    expect(frames).toEqual([{ event: 'delta', data: 'line1\nline2' }])
  })

  it('keeps multibyte UTF-8 (letters and emoji) cut at chunk boundaries', async () => {
    const text = 'Jaringan aman — café 日本語 🛡️ ok'
    const data = bytes(`event: delta\ndata: ${JSON.stringify({ text })}\n\nevent: done\ndata: {}\n\n`)
    for (let cut = 1; cut < data.length; cut++) {
      const frames = await framesFromBytes(split(data, [cut]))
      expect((JSON.parse(frames[0].data) as { text: string }).text).toBe(text)
    }
    const triple = await framesFromBytes(split(data, [20, 33, 34, 47, 60]))
    expect((JSON.parse(triple[0].data) as { text: string }).text).toBe(text)
  })

  it('flushes a dangling partial character instead of dropping the stream', async () => {
    const data = bytes('event: delta\ndata: {"t": "🛡️"}')
    const frames = await framesFromBytes([data.slice(0, data.length - 3), data.slice(data.length - 3)])
    expect(frames).toHaveLength(1)
  })
})

describe('SSE parser', () => {
  it('parses event and data lines', () => {
    expect(parseFrame('event: delta\ndata: {"text": "hi"}')).toEqual({ event: 'delta', data: '{"text": "hi"}' })
    expect(parseFrame(': comment only')).toBeNull()
    expect(parseFrame('data: x')).toEqual({ event: 'message', data: 'x' })
  })

  it('yields delta frames then done, even when a frame is split across chunks', async () => {
    const frames = await collect([
      'event: delta\ndata: {"text": "Hel"}\n\nevent: del',
      'ta\ndata: {"text": "lo"}\n\nevent: done\r\ndata: {"fallback": false}\r\n\r\n',
    ])
    expect(frames.map((f) => f.event)).toEqual(['delta', 'delta', 'done'])
    expect(JSON.parse(frames[1].data)).toEqual({ text: 'lo' })
  })

  it('yields an error frame and a trailing frame without a final blank line', async () => {
    const frames = await collect(['event: error\ndata: {"code": "timeout"}'])
    expect(frames).toEqual([{ event: 'error', data: '{"code": "timeout"}' }])
  })
})

/**
 * Minimal Server-Sent Events parser for fetch() streams (EventSource cannot POST).
 * Frames are separated by a blank line; each has `event:` and `data:` lines.
 */
export interface SseFrame {
  event: string
  data: string
}

export function parseFrame(block: string): SseFrame | null {
  let event = 'message'
  const data: string[] = []
  for (const line of block.split('\n')) {
    if (line.startsWith(':') || line === '') continue
    const i = line.indexOf(':')
    const field = i === -1 ? line : line.slice(0, i)
    const value = i === -1 ? '' : line.slice(i + 1).replace(/^ /, '')
    if (field === 'event') event = value
    else if (field === 'data') data.push(value)
  }
  return data.length ? { event, data: data.join('\n') } : null
}

/**
 * Normalise line endings of the WHOLE buffer (\r\n and lone \r become \n). A trailing \r is held back,
 * because its \n may arrive in the next chunk; normalising each chunk on its own would miss that pair.
 */
export function normalizeEol(text: string, final: boolean): string {
  const hold = !final && text.endsWith('\r')
  const body = hold ? text.slice(0, -1) : text
  return body.replace(/\r\n/g, '\n').replace(/\r/g, '\n') + (hold ? '\r' : '')
}

/**
 * Read an SSE response body and yield complete frames as they arrive.
 * - the buffer keeps the unfinished remainder between reads (an event may be split anywhere);
 * - many events in one chunk are all processed;
 * - bytes are decoded with `stream: true`, so a multibyte UTF-8 character cut at a chunk boundary survives;
 * - when the stream ends, the decoder and the remaining buffer are flushed (last event without a blank line).
 */
export async function* readSse(body: ReadableStream<Uint8Array>): AsyncGenerator<SseFrame> {
  const reader = body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  function* drain(final: boolean): Generator<SseFrame> {
    buffer = normalizeEol(buffer, final)
    let cut = buffer.indexOf('\n\n')
    while (cut !== -1) {
      const frame = parseFrame(buffer.slice(0, cut))
      buffer = buffer.slice(cut + 2)
      if (frame) yield frame
      cut = buffer.indexOf('\n\n')
    }
  }

  try {
    for (;;) {
      const { value, done } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      yield* drain(false)
    }
    buffer += decoder.decode() // flush a dangling partial character
    yield* drain(true)
    const rest = parseFrame(buffer.trim())
    if (rest) yield rest
  } finally {
    reader.releaseLock()
  }
}

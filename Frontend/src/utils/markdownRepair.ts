/**
 * Make a possibly CUT-OFF text safe to render: an unclosed ` or ** (or *) at the end would otherwise show
 * stray markers. Open spans are closed; a dangling lone marker with no content is dropped.
 * Only the last unfinished line is touched; complete text is returned unchanged.
 */
export function repairPartial(src: string): string {
  const nl = src.lastIndexOf('\n')
  const head = src.slice(0, nl + 1)
  let tail = src.slice(nl + 1)
  // Unterminated fenced code block is handled by the block parser (it simply ends at the text end).
  if (/^```/.test(tail) || head.split('\n').filter((l) => l.startsWith('```')).length % 2 === 1) return src
  tail = tail.replace(/(\*\*|\*|`)$/, (m, mark: string, off: number) =>
    // A marker with nothing after it: drop it unless it closes a span that opened earlier on the line.
    (tail.slice(0, off).split(mark).length - 1) % 2 === 1 ? m : '')
  const ticks = (tail.match(/`/g) ?? []).length
  if (ticks % 2 === 1) tail += '`'
  const withoutCode = tail.replace(/`[^`]*`/g, '')
  if (((withoutCode.match(/\*\*/g) ?? []).length) % 2 === 1) tail += '**'
  return head + tail
}
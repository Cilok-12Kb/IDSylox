import { Check, Copy } from 'lucide-react'
import { Fragment, useState, type ReactNode } from 'react'
import { repairPartial } from '../utils/markdownRepair'

/**
 * Tiny, safe markdown renderer (no HTML injection; everything becomes React nodes).
 * Supports: #/##/### headings, **bold**, *italic*, `code`, fenced code blocks,
 * ordered/unordered lists, blockquotes, paragraphs. Enough for assistant reports.
 */

function inline(text: string): ReactNode[] {
  const out: ReactNode[] = []
  const re = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g
  let last = 0
  let m: RegExpExecArray | null
  let k = 0
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(text.slice(last, m.index))
    const t = m[0]
    if (t.startsWith('**')) out.push(<strong key={k++} className="font-semibold text-fg">{t.slice(2, -2)}</strong>)
    else if (t.startsWith('`')) out.push(<code key={k++} className="rounded bg-bg px-1 py-0.5 font-mono text-[0.85em] text-fg">{t.slice(1, -1)}</code>)
    else out.push(<em key={k++}>{t.slice(1, -1)}</em>)
    last = m.index + t.length
  }
  if (last < text.length) out.push(text.slice(last))
  return out
}

function CodeBlock({ code, lang }: { code: string; lang: string }) {
  const [copied, setCopied] = useState(false)
  const copy = () => {
    void navigator.clipboard?.writeText(code).then(() => {
      setCopied(true)
      setTimeout(() => setCopied(false), 1500)
    })
  }
  return (
    <div className="my-2 overflow-hidden glass-ctl bg-bg">
      <div className="flex items-center justify-between border-b border-line px-3 py-1 text-xs text-muted">
        <span className="font-mono">{lang || 'text'}</span>
        <button type="button" onClick={copy} className="flex min-h-8 items-center gap-1 text-fg-2 hover:text-fg" aria-label="Copy code">
          {copied ? <Check size={12} aria-hidden /> : <Copy size={12} aria-hidden />}
          {copied ? 'Copied' : 'Copy'}
        </button>
      </div>
      <pre className="overflow-x-auto p-3 font-mono text-xs leading-relaxed text-fg-2"><code>{code}</code></pre>
    </div>
  )
}

type Block =
  | { t: 'h'; level: number; text: string }
  | { t: 'code'; lang: string; code: string }
  | { t: 'ul' | 'ol'; items: string[]; start: number }
  | { t: 'quote'; text: string }
  | { t: 'p'; text: string }

function parse(src: string): Block[] {
  const lines = src.split('\n')
  const blocks: Block[] = []
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i]
    const fence = /^```(\w*)/.exec(line)
    if (fence) {
      const buf: string[] = []
      i++
      while (i < lines.length && !lines[i].startsWith('```')) buf.push(lines[i++])
      blocks.push({ t: 'code', lang: fence[1], code: buf.join('\n') })
      continue
    }
    const h = /^(#{1,3})\s+(.*)/.exec(line)
    if (h) { blocks.push({ t: 'h', level: h[1].length, text: h[2] }); continue }
    if (line.startsWith('>')) { blocks.push({ t: 'quote', text: line.replace(/^>\s?/, '') }); continue }
    const li = /^(\d+\.|-)\s+(.*)/.exec(line)
    if (li) {
      const kind = li[1] === '-' ? 'ul' : 'ol'
      const prev = blocks[blocks.length - 1]
      if (prev && prev.t === kind) prev.items.push(li[2])
      else blocks.push({ t: kind, items: [li[2]], start: kind === 'ol' ? parseInt(li[1], 10) : 1 })
      continue
    }
    if (line.trim() === '') continue
    const prev = blocks[blocks.length - 1]
    if (prev && prev.t === 'p') prev.text += ' ' + line.trim()
    else blocks.push({ t: 'p', text: line.trim() })
  }
  return blocks
}

export function Markdown({ source }: { source: string }) {
  return (
    <div className="space-y-2 leading-relaxed">
      {parse(repairPartial(source)).map((b, i) => {
        switch (b.t) {
          case 'h':
            return b.level === 1
              ? <h3 key={i} className="font-display text-base font-semibold text-fg">{inline(b.text)}</h3>
              : <h4 key={i} className="pt-2 font-display text-sm font-semibold text-fg">{inline(b.text)}</h4>
          case 'code':
            return <CodeBlock key={i} code={b.code} lang={b.lang} />
          case 'ul':
            return <ul key={i} className="list-disc space-y-1 pl-5">{b.items.map((x, j) => <li key={j}>{inline(x)}</li>)}</ul>
          case 'ol':
            return <ol key={i} start={b.start} className="list-decimal space-y-1 pl-5">{b.items.map((x, j) => <li key={j}>{inline(x)}</li>)}</ol>
          case 'quote':
            return <blockquote key={i} className="border-l-2 border-accent pl-3 text-muted">{inline(b.text)}</blockquote>
          default:
            return <Fragment key={i}><p>{inline(b.text)}</p></Fragment>
        }
      })}
    </div>
  )
}

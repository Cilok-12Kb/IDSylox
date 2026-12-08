import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { Markdown } from '../components/Markdown'
import { repairPartial } from '../utils/markdownRepair'

afterEach(cleanup)

const text = (src: string) => render(<Markdown source={src} />).container.textContent ?? ''

describe('Markdown with a cut-off tail', () => {
  it('never shows a stray backtick or ** when the stream stops inside inline code/bold', () => {
    expect(text('Jalankan `sudo ufw deny from 192.168.56.10')).toBe('Jalankan sudo ufw deny from 192.168.56.10')
    expect(text('Ini **penting dan belum ditutup')).toBe('Ini penting dan belum ditutup')
    expect(text('Akhir dengan marker `')).toBe('Akhir dengan marker')  // paragraf di-trim parser
    expect(text('Akhir dengan bold **')).toBe('Akhir dengan bold')
  })

  it('renders the cut-off span as code/bold instead of raw markers', () => {
    const { container } = render(<Markdown source={'Cek `journalctl -u ssh'} />)
    expect(container.querySelector('code')?.textContent).toBe('journalctl -u ssh')
    cleanup()
    const b = render(<Markdown source={'**Tebal'} />).container
    expect(b.querySelector('strong')?.textContent).toBe('Tebal')
  })

  it('leaves complete text and fenced code untouched', () => {
    const ok = 'Gunakan `ufw status` dan **hati-hati**.'
    expect(repairPartial(ok)).toBe(ok)
    const fenced = '```bash\nsudo ufw status\n'
    expect(repairPartial(fenced)).toBe(fenced)
    expect(text(fenced)).toContain('sudo ufw status')
  })

  it('only repairs the last line', () => {
    expect(repairPartial('baris `a` selesai\nbaris `b')).toBe('baris `a` selesai\nbaris `b`')
    expect(repairPartial('')).toBe('')
  })
})

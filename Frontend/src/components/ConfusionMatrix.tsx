import type { AttackClass } from '../types'
import { colors } from '../theme/tokens'

function hexToRgb(hex: string): [number, number, number] {
  const n = parseInt(hex.slice(1), 16)
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255]
}
// Warna data — sengaja TIDAK mengikuti tema. Jangan diganti saat redesign.
const ACCENT = hexToRgb(colors.data.base)
const BG = hexToRgb(colors.data.bg)

/** Row-normalized heatmap: each cell = share of the actual class (recall view). Counts shown in the title. */
/** `classNames` = class order of `matrix`, taken from the backend response (never assumed). */
export function ConfusionMatrix({ matrix, classNames }: { matrix: number[][]; classNames: AttackClass[] }) {
  return (
    <div className="overflow-x-auto">
      {/* Heatmap cells encode data: solid black backdrop, no blur/opacity/filter. */}
      <div className="mx-auto w-fit rounded-ctl border border-line bg-black p-3">
      <table className="mx-auto border-separate border-spacing-0.5 text-[11px]" aria-label="Confusion matrix, rows are actual class, columns are predicted class">
        <thead>
          <tr>
            <th className="p-1 text-right text-muted" scope="col"><span className="sr-only">Actual / Predicted</span></th>
            {classNames.map((c) => (
              <th key={c} scope="col" className="h-24 w-9 align-bottom font-normal text-muted">
                <span className="inline-block origin-bottom-left -rotate-45 whitespace-nowrap">{c}</span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {matrix.map((row, i) => {
            const total = row.reduce((s, v) => s + v, 0) || 1
            return (
              <tr key={classNames[i]}>
                <th scope="row" className="whitespace-nowrap pr-2 text-right font-normal text-muted">{classNames[i]}</th>
                {row.map((v, j) => {
                  const share = v / total
                  // sqrt boosts faint off-diagonal errors so they stay visible.
                  const t = Math.sqrt(share)
                  const [r, g, b] = [0, 1, 2].map((k) => Math.round(BG[k] + (ACCENT[k] - BG[k]) * t))
                  return (
                    <td
                      key={j}
                      title={`Actual ${classNames[i]} → predicted ${classNames[j]}: ${v.toLocaleString('en-US')} (${(share * 100).toFixed(1)}%)`}
                      className="num h-9 w-9 rounded-[4px] text-center"
                      style={{ backgroundColor: `rgb(${r},${g},${b})`, color: t > 0.55 ? colors.data.textDark : colors.data.textLight }}
                    >
                      {share >= 0.005 ? (share * 100).toFixed(share >= 0.1 ? 0 : 1) : ''}
                    </td>
                  )
                })}
              </tr>
            )
          })}
        </tbody>
      </table>
      </div>
      <p className="mt-3 text-center text-xs text-muted">Rows: actual class · Columns: predicted · Values: % of actual class</p>
    </div>
  )
}

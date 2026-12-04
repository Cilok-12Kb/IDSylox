import { BrainCircuit, Target, Workflow } from 'lucide-react'
import { pixelMap, totalFeatures } from '../constants/pixelMap'
import { ATTACK_CLASSES } from '../types'
import { useCallback, useEffect, useState } from 'react'
import { ConfusionMatrix } from '../components/ConfusionMatrix'
import { Card, ClassDot, ErrorState, LiquidFill, Skeleton, PageHeader } from '../components/ui'
import { getModelInfo } from '../services'
import type { ModelInfo } from '../types'

const pct = (n: number) => `${(n * 100).toFixed(2)}%`
const int = (n: number) => n.toLocaleString('en-US')

function Fact({ k, v }: { k: string; v: string }) {
  return (
    <div className="glass-1 p-4">
      <p className="text-muted">{k}</p>
      <p className="num mt-1 break-words text-lg font-semibold">{v}</p>
    </div>
  )
}

export function ModelPage() {
  const [m, setM] = useState<ModelInfo | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const load = useCallback(() => {
    getModelInfo().then(setM, (e: Error) => setErr(e.message))
  }, [])
  useEffect(load, [load])

  if (err) return <ErrorState message={err} onRetry={() => { setErr(null); load() }} />
  if (!m) return <div className="space-y-4" aria-busy="true"><Skeleton className="h-10 w-64" /><Skeleton className="h-32" /><Skeleton className="h-96" /></div>

  return (
    <div className="space-y-4">
      <PageHeader icon={BrainCircuit} title="Model" subtitle={<>Detection model information. <span className="text-sev-medium-fg">Placeholder values — real numbers come from the research model.</span></>} />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Fact k="Name / version" v={`${m.name} · ${m.version}`} />
        <Fact k="Dataset" v={m.dataset.name} />
        <Fact k="Trained" v={new Date(m.trainedAt).toISOString().slice(0, 10)} />
        <Fact k="Model file" v={`${m.fileName} · ${m.fileSizeMb.toFixed(1)} MB`} />
        <Fact k="Framework" v={m.framework} />
        <Fact k="Avg inference latency" v={`${m.avgLatencyMs} ms (CPU)`} />
        <Fact k="Samples (train / val / test)" v={`${int(m.dataset.train)} / ${int(m.dataset.validation)} / ${int(m.dataset.test)}`} />
        <Fact k="Parameters" v={int(m.architecture.totalParams)} />
      </div>

      <Card title="Representation" icon={Workflow}>
        <p className="mb-3 text-sm text-muted">
          Adaptive-Resolution Flow-as-Image: important features get a {pixelMap.blockSize}×{pixelMap.blockSize} pixel block, regular features 1 pixel, the rest is padding.
        </p>
        <ol className="grid gap-2 text-sm sm:grid-cols-2 xl:grid-cols-3" aria-label="Representation pipeline">
          {[
            { t: 'NetFlow', d: m.dataset.name },
            { t: 'Preprocessing', d: `RobustScaler + one-hot, ${totalFeatures} features` },
            { t: 'Feature ranking', d: `XGBoost (gain), top ${pixelMap.counts.important} important` },
            { t: 'Adaptive pixel allocation', d: `IGTD per zone · ${pixelMap.counts.important} × ${pixelMap.blockSize * pixelMap.blockSize} px + ${pixelMap.counts.regular} × 1 px + ${pixelMap.counts.padding} padding` },
            { t: 'Image', d: `${pixelMap.imgRows}×${pixelMap.imgCols} · important zone ${pixelMap.importantZonePixels}×${pixelMap.importantZonePixels} px` },
            { t: 'CNN', d: `${ATTACK_CLASSES.length} classes` },
          ].map((s, i) => (
            <li key={s.t} className="glass-1 p-3">
              <p className="text-xs text-muted">{i + 1}. {s.t}</p>
              <p className="num mt-0.5">{s.d}</p>
            </li>
          ))}
        </ol>
      </Card>

      <Card title="Model accuracy" icon={Target}>
        <div className="flex flex-wrap items-center gap-6">
          <LiquidFill value={m.overall.accuracy * 100} label="Overall accuracy" size={120}>
            <span className="font-display text-2xl font-semibold tabular-nums">{(m.overall.accuracy * 100).toFixed(1)}%</span>
          </LiquidFill>
          <p className="max-w-md text-sm text-muted">Share of test-set flows classified correctly. The vessel fills up to the measured accuracy.</p>
        </div>
      </Card>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Fact k="Overall accuracy" v={pct(m.overall.accuracy)} />
        <Fact k="Macro precision" v={pct(m.overall.macroPrecision)} />
        <Fact k="Macro recall" v={pct(m.overall.macroRecall)} />
        <Fact k="Macro F1" v={pct(m.overall.macroF1)} />
      </div>

      <Card title="Per-class metrics (test set)">
        <div className="-mx-5 overflow-x-auto">
          <table className="w-full min-w-[560px] text-left">
            <thead className="bg-panel text-xs uppercase text-muted">
              <tr className="border-b border-line">
                {['Class', 'Accuracy', 'Precision', 'Recall', 'F1', 'Support'].map((h, i) => <th key={h} className={`px-4 py-2 font-medium ${i > 0 ? 'text-right' : ''}`}>{h}</th>)}
              </tr>
            </thead>
            <tbody>
              {m.metrics.map((x) => (
                <tr key={x.attackClass} className="border-b border-line last:border-0">
                  <td className="px-4 py-2"><ClassDot attackClass={x.attackClass} /></td>
                  <td className="num px-4 py-2 text-right">{pct(x.accuracy)}</td>
                  <td className="num px-4 py-2 text-right">{pct(x.precision)}</td>
                  <td className="num px-4 py-2 text-right">{pct(x.recall)}</td>
                  <td className="num px-4 py-2 text-right">{pct(x.f1)}</td>
                  <td className="num px-4 py-2 text-right text-fg-2">{int(x.support)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <div className="grid gap-4 xl:grid-cols-2">
        <Card title="Confusion matrix"><ConfusionMatrix matrix={m.confusion} /></Card>
        <Card title="Architecture">
          <p className="mb-3 text-muted">Input: <span className="num text-fg-2">{m.architecture.input}</span></p>
          <div className="-mx-5 overflow-x-auto">
            <table className="w-full min-w-[460px] text-left">
              <thead className="bg-panel text-xs uppercase text-muted">
                <tr className="border-b border-line">
                  <th className="px-4 py-2 font-medium">Layer</th><th className="px-4 py-2 font-medium">Type</th>
                  <th className="px-4 py-2 font-medium">Output</th><th className="px-4 py-2 text-right font-medium">Params</th>
                </tr>
              </thead>
              <tbody className="text-xs">
                {m.architecture.layers.map((l) => (
                  <tr key={l.name} className="border-b border-line last:border-0">
                    <td className="num px-4 py-2 text-fg">{l.name}</td>
                    <td className="px-4 py-2 text-fg-2">{l.type}</td>
                    <td className="num px-4 py-2">{l.output}</td>
                    <td className="num px-4 py-2 text-right">{int(l.params)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </div>
    </div>
  )
}

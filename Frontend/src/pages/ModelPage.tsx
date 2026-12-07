import { BrainCircuit, Target, Workflow } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { pixelMap, totalFeatures } from '../constants/pixelMap'
import { ConfusionMatrix } from '../components/ConfusionMatrix'
import { InfoTip } from '../components/InfoTip'
import { Card, ClassDot, ErrorState, LiquidFill, Skeleton, PageHeader } from '../components/ui'
import { getModelInfo } from '../services'
import type { ModelInfo } from '../types'

const pct = (n: number) => `${(n * 100).toFixed(2)}%`
const int = (n: number) => n.toLocaleString('en-US')
const IMBALANCE_HINT =
  'The dataset is highly imbalanced (Benign ~95%): high accuracy can mislead. Macro-F1 and MCC are more honest for rare attack classes.'

function Fact({ k, v, hint }: { k: string; v: string; hint?: string }) {
  return (
    <div className="glass-1 p-4">
      <p className="flex items-center gap-1 text-muted">
        {k}
        {hint && <InfoTip text={hint} />}
      </p>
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

  // Real values come from the backend (extra.representation). Mock mode falls back to the static pixel map.
  const rep = m.extra?.representation ?? {
    blockSize: pixelMap.blockSize, nFeatures: totalFeatures, nImportantFeatures: pixelMap.counts.important,
    nRegularFeatures: pixelMap.counts.regular, nPaddingPixels: pixelMap.counts.padding, imgRows: pixelMap.imgRows,
    imgCols: pixelMap.imgCols, channels: 3, importantZone: { gridSize: 12, pixels: pixelMap.importantZonePixels },
    colormap: 'viridis', mappingHash: 'mock',
  }

  return (
    <div className="space-y-4">
      <PageHeader icon={BrainCircuit} title="Model" subtitle={<>Detection model information. <span className="text-muted">Measured on the held-out test set of the research model.</span></>} />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Fact k="Name / version" v={`${m.name} · ${m.version}`} />
        <Fact k="Dataset" v={m.dataset.name} />
        <Fact k="Trained" v={new Date(m.trainedAt).toISOString().slice(0, 10)} />
        <Fact k="Model file" v={`${m.fileName} · ${m.fileSizeMb.toFixed(1)} MB`} />
        <Fact k="Framework" v={m.framework} />
        <Fact k="Inference latency" v={m.latency.device === 'backend-cpu' ? `${m.latency.valueMs} ms (batch 1) / ${m.latency.batch64Ms ?? '—'} ms (batch 64) · backend CPU` : `${m.latency.valueMs} ms (batch 1) · training GPU`} />
        <Fact k="Samples (after dedup)" v={int(m.dataset.samples)} />
        <Fact k="Split (train / val / test)" v={`${int(m.dataset.train)} / ${int(m.dataset.validation)} / ${int(m.dataset.test)}`} />
        <Fact k="Parameters" v={int(m.architecture.totalParams)} />
      </div>

      <Card title="Representation" icon={Workflow}>
        <p className="mb-3 text-sm text-muted">
          Adaptive-Resolution Flow-as-Image: important features get a {rep.blockSize}×{rep.blockSize} pixel block, regular features 1 pixel, the rest is padding.
        </p>
        <ol className="grid gap-2 text-sm sm:grid-cols-2 xl:grid-cols-3" aria-label="Representation pipeline">
          {[
            { t: 'NetFlow', d: m.dataset.name },
            { t: 'Preprocessing', d: `RobustScaler + one-hot, ${rep.nFeatures} features` },
            { t: 'Feature ranking', d: `XGBoost (gain), top ${rep.nImportantFeatures} important` },
            { t: 'Adaptive pixel allocation', d: `${rep.nImportantFeatures} × ${rep.blockSize * rep.blockSize} px + ${rep.nRegularFeatures} × 1 px + ${rep.nPaddingPixels} padding` },
            { t: 'Image', d: `${rep.imgRows}×${rep.imgCols}×${rep.channels} · important zone ${rep.importantZone.pixels}×${rep.importantZone.pixels} px (${rep.colormap})` },
            { t: 'CNN', d: `${m.classNames.length} classes · ${m.architecture.totalParams.toLocaleString('en-US')} params` },
          ].map((s, i) => (
            <li key={s.t} className="glass-1 p-3">
              <p className="text-xs text-muted">{i + 1}. {s.t}</p>
              <p className="num mt-0.5">{s.d}</p>
            </li>
          ))}
        </ol>
        <p className="num mt-3 text-xs text-muted">Mapping hash {rep.mappingHash.slice(0, 12)}</p>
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
        <Fact k="Overall accuracy" v={pct(m.overall.accuracy)} hint={IMBALANCE_HINT} />
        <Fact k="Macro-F1" v={pct(m.overall.macroF1)} hint={IMBALANCE_HINT} />
        <Fact k="MCC" v={m.extra ? m.extra.headline.mcc.toFixed(3) : '\u2014'} hint={IMBALANCE_HINT} />
        <Fact k="Macro precision" v={pct(m.overall.macroPrecision)} />
        <Fact k="Macro recall" v={pct(m.overall.macroRecall)} />
      </div>

      <Card title="Per-class metrics (test set)">
        <div className="-mx-5 overflow-x-auto">
          <table className="w-full min-w-[560px] text-left">
            <thead className="bg-panel text-xs uppercase text-muted">
              <tr className="border-b border-line">
                {['Class', 'Precision', 'Recall', 'F1', 'PR-AUC', 'Support'].map((h, i) => <th key={h} className={`px-4 py-2 font-medium ${i > 0 ? 'text-right' : ''}`}>{h}</th>)}
              </tr>
            </thead>
            <tbody>
              {m.metrics.map((x) => (
                <tr key={x.attackClass} className="border-b border-line last:border-0">
                  <td className="px-4 py-2"><ClassDot attackClass={x.attackClass} /></td>
                  <td className="num px-4 py-2 text-right">{pct(x.precision)}</td>
                  <td className="num px-4 py-2 text-right">{pct(x.recall)}</td>
                  <td className="num px-4 py-2 text-right">{pct(x.f1)}</td>
                  <td className="num px-4 py-2 text-right">{pct(x.prAuc)}</td>
                  <td className="num px-4 py-2 text-right text-fg-2">{int(x.support)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <div className="grid gap-4 xl:grid-cols-2">
        <Card title="Confusion matrix"><ConfusionMatrix matrix={m.confusion} classNames={m.classNames} /></Card>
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

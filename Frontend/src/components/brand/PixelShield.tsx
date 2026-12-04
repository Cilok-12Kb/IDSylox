import { useId, type CSSProperties } from 'react'
import { accent } from '../../theme/tokens'
import './splash.css'

/** Animation mode: loop = full cycle, intro = one-shot that ends on the complete logo, idle = complete logo + slow scan. */
export type ShieldMode = 'loop' | 'intro' | 'idle'

/** Per-pixel CSS variables: --o final opacity, --d delay (identical to the reference file). */
const v = (o: number, d: string) => ({ '--o': o, '--d': d }) as CSSProperties

/**
 * Pixel Shield with the Adaptive-Resolution layout: the 9 large 2x2 blocks (top-left) are the most
 * important features and animate FIRST; the small 1x1 pixels (all other features) follow in a wave.
 * Markup is a 1:1 port of docs/idsylox-loader-reference.html (positions, sizes, --o, --d unchanged).
 */
export function PixelShield({ mode, size }: { mode: ShieldMode; size: number }) {
  // Unique gradient ids per instance (url(#id) breaks when the first same-id SVG is display:none or unmounted).
  const uid = useId().replace(/[^a-zA-Z0-9]/g, '')
  return (
    <svg className={`splash-lg splash-${mode}`} viewBox="0 0 100 100" width={size} height={size} aria-hidden="true">
      <defs>
        <linearGradient id={`${uid}-ig`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor={accent.from} />
          <stop offset="1" stopColor={accent.to} />
        </linearGradient>
        <linearGradient id={`${uid}-igs`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor={accent.from} stopOpacity="0" />
          <stop offset=".5" stopColor={accent.from} stopOpacity=".55" />
          <stop offset="1" stopColor={accent.from} stopOpacity="0" />
        </linearGradient>
        <clipPath id={`${uid}-igc`}>
          <path d="M50 11.5 L81.5 22 V46.5 C81.5 66 68.5 80 50 88 C31.5 80 18.5 66 18.5 46.5 V22 Z" />
        </clipPath>
      </defs>
      <path className="splash-sh" stroke={`url(#${uid}-ig)`} d="M50 4 L88 16.5 V46 C88 70 72 86.5 50 96 C28 86.5 12 70 12 46 V16.5 Z" pathLength="1" />
      <g clipPath={`url(#${uid}-igc)`} fill={`url(#${uid}-ig)`}>
        <rect className="splash-b" x="19.2" y="15.7" width="9.15" height="9.15" style={v(0.86, '0.45s')} />
        <rect className="splash-b" x="29.7" y="15.7" width="9.15" height="9.15" style={v(0.89, '0.54s')} />
        <rect className="splash-b" x="40.2" y="15.7" width="9.15" height="9.15" style={v(0.98, '0.63s')} />
        <rect className="splash-b" x="19.2" y="26.2" width="9.15" height="9.15" style={v(0.87, '0.54s')} />
        <rect className="splash-b" x="29.7" y="26.2" width="9.15" height="9.15" style={v(0.88, '0.63s')} />
        <rect className="splash-b" x="40.2" y="26.2" width="9.15" height="9.15" style={v(0.90, '0.72s')} />
        <rect className="splash-b" x="19.2" y="36.7" width="9.15" height="9.15" style={v(0.80, '0.63s')} />
        <rect className="splash-b" x="29.7" y="36.7" width="9.15" height="9.15" style={v(0.88, '0.72s')} />
        <rect className="splash-b" x="40.2" y="36.7" width="9.15" height="9.15" style={v(0.91, '0.81s')} />
        <rect className="splash-s" x="50.7" y="15.7" width="3.90" height="3.90" style={v(0.70, '1.16s')} />
        <rect className="splash-s" x="55.9" y="15.7" width="3.90" height="3.90" style={v(0.36, '1.20s')} />
        <rect className="splash-s" x="61.2" y="15.7" width="3.90" height="3.90" style={v(0.41, '1.23s')} />
        <rect className="splash-s" x="66.4" y="15.7" width="3.90" height="3.90" style={v(0.28, '1.27s')} />
        <rect className="splash-s" x="71.7" y="15.7" width="3.90" height="3.90" style={v(0.57, '1.30s')} />
        <rect className="splash-s" x="76.9" y="15.7" width="3.90" height="3.90" style={v(0.48, '1.33s')} />
        <rect className="splash-s" x="82.2" y="15.7" width="3.90" height="3.90" style={v(0.14, '1.37s')} />
        <rect className="splash-s" x="50.7" y="20.9" width="3.90" height="3.90" style={v(0.81, '1.20s')} />
        <rect className="splash-s" x="55.9" y="20.9" width="3.90" height="3.90" style={v(0.77, '1.23s')} />
        <rect className="splash-s" x="61.2" y="20.9" width="3.90" height="3.90" style={v(0.59, '1.27s')} />
        <rect className="splash-s" x="66.4" y="20.9" width="3.90" height="3.90" style={v(0.53, '1.30s')} />
        <rect className="splash-s" x="71.7" y="20.9" width="3.90" height="3.90" style={v(0.29, '1.33s')} />
        <rect className="splash-s" x="76.9" y="20.9" width="3.90" height="3.90" style={v(0.18, '1.37s')} />
        <rect className="splash-s" x="82.2" y="20.9" width="3.90" height="3.90" style={v(0.37, '1.41s')} />
        <rect className="splash-s" x="50.7" y="26.2" width="3.90" height="3.90" style={v(0.42, '1.23s')} />
        <rect className="splash-s" x="55.9" y="26.2" width="3.90" height="3.90" style={v(0.44, '1.27s')} />
        <rect className="splash-s" x="61.2" y="26.2" width="3.90" height="3.90" style={v(0.42, '1.30s')} />
        <rect className="splash-s" x="66.4" y="26.2" width="3.90" height="3.90" style={v(0.28, '1.33s')} />
        <rect className="splash-s" x="71.7" y="26.2" width="3.90" height="3.90" style={v(0.43, '1.37s')} />
        <rect className="splash-s" x="76.9" y="26.2" width="3.90" height="3.90" style={v(0.38, '1.41s')} />
        <rect className="splash-s" x="82.2" y="26.2" width="3.90" height="3.90" style={v(0.52, '1.44s')} />
        <rect className="splash-s" x="50.7" y="31.4" width="3.90" height="3.90" style={v(0.63, '1.27s')} />
        <rect className="splash-s" x="55.9" y="31.4" width="3.90" height="3.90" style={v(0.64, '1.30s')} />
        <rect className="splash-s" x="61.2" y="31.4" width="3.90" height="3.90" style={v(0.54, '1.33s')} />
        <rect className="splash-s" x="66.4" y="31.4" width="3.90" height="3.90" style={v(0.57, '1.37s')} />
        <rect className="splash-s" x="71.7" y="31.4" width="3.90" height="3.90" style={v(0.43, '1.41s')} />
        <rect className="splash-s" x="76.9" y="31.4" width="3.90" height="3.90" style={v(0.31, '1.44s')} />
        <rect className="splash-s" x="82.2" y="31.4" width="3.90" height="3.90" style={v(0.59, '1.48s')} />
        <rect className="splash-s" x="50.7" y="36.7" width="3.90" height="3.90" style={v(0.84, '1.30s')} />
        <rect className="splash-s" x="55.9" y="36.7" width="3.90" height="3.90" style={v(0.73, '1.33s')} />
        <rect className="splash-s" x="61.2" y="36.7" width="3.90" height="3.90" style={v(0.63, '1.37s')} />
        <rect className="splash-s" x="66.4" y="36.7" width="3.90" height="3.90" style={v(0.41, '1.41s')} />
        <rect className="splash-s" x="71.7" y="36.7" width="3.90" height="3.90" style={v(0.33, '1.44s')} />
        <rect className="splash-s" x="76.9" y="36.7" width="3.90" height="3.90" style={v(0.31, '1.48s')} />
        <rect className="splash-s" x="82.2" y="36.7" width="3.90" height="3.90" style={v(0.17, '1.51s')} />
        <rect className="splash-s" x="50.7" y="41.9" width="3.90" height="3.90" style={v(0.72, '1.33s')} />
        <rect className="splash-s" x="55.9" y="41.9" width="3.90" height="3.90" style={v(0.52, '1.37s')} />
        <rect className="splash-s" x="61.2" y="41.9" width="3.90" height="3.90" style={v(0.68, '1.41s')} />
        <rect className="splash-s" x="66.4" y="41.9" width="3.90" height="3.90" style={v(0.43, '1.44s')} />
        <rect className="splash-s" x="71.7" y="41.9" width="3.90" height="3.90" style={v(0.65, '1.48s')} />
        <rect className="splash-s" x="76.9" y="41.9" width="3.90" height="3.90" style={v(0.56, '1.51s')} />
        <rect className="splash-s" x="82.2" y="41.9" width="3.90" height="3.90" style={v(0.14, '1.54s')} />
        <rect className="splash-s" x="19.2" y="47.2" width="3.90" height="3.90" style={v(0.44, '1.16s')} />
        <rect className="splash-s" x="24.4" y="47.2" width="3.90" height="3.90" style={v(0.78, '1.20s')} />
        <rect className="splash-s" x="29.7" y="47.2" width="3.90" height="3.90" style={v(0.60, '1.23s')} />
        <rect className="splash-s" x="34.9" y="47.2" width="3.90" height="3.90" style={v(0.84, '1.27s')} />
        <rect className="splash-s" x="40.2" y="47.2" width="3.90" height="3.90" style={v(0.57, '1.30s')} />
        <rect className="splash-s" x="45.4" y="47.2" width="3.90" height="3.90" style={v(0.41, '1.33s')} />
        <rect className="splash-s" x="50.7" y="47.2" width="3.90" height="3.90" style={v(0.63, '1.37s')} />
        <rect className="splash-s" x="55.9" y="47.2" width="3.90" height="3.90" style={v(0.66, '1.41s')} />
        <rect className="splash-s" x="61.2" y="47.2" width="3.90" height="3.90" style={v(0.40, '1.44s')} />
        <rect className="splash-s" x="66.4" y="47.2" width="3.90" height="3.90" style={v(0.28, '1.48s')} />
        <rect className="splash-s" x="71.7" y="47.2" width="3.90" height="3.90" style={v(0.35, '1.51s')} />
        <rect className="splash-s" x="76.9" y="47.2" width="3.90" height="3.90" style={v(0.60, '1.54s')} />
        <rect className="splash-s" x="82.2" y="47.2" width="3.90" height="3.90" style={v(0.46, '1.58s')} />
        <rect className="splash-s" x="19.2" y="52.4" width="3.90" height="3.90" style={v(0.37, '1.20s')} />
        <rect className="splash-s" x="24.4" y="52.4" width="3.90" height="3.90" style={v(0.45, '1.23s')} />
        <rect className="splash-s" x="29.7" y="52.4" width="3.90" height="3.90" style={v(0.40, '1.27s')} />
        <rect className="splash-s" x="34.9" y="52.4" width="3.90" height="3.90" style={v(0.38, '1.30s')} />
        <rect className="splash-s" x="40.2" y="52.4" width="3.90" height="3.90" style={v(0.71, '1.33s')} />
        <rect className="splash-s" x="45.4" y="52.4" width="3.90" height="3.90" style={v(0.42, '1.37s')} />
        <rect className="splash-s" x="50.7" y="52.4" width="3.90" height="3.90" style={v(0.57, '1.41s')} />
        <rect className="splash-s" x="55.9" y="52.4" width="3.90" height="3.90" style={v(0.49, '1.44s')} />
        <rect className="splash-s" x="61.2" y="52.4" width="3.90" height="3.90" style={v(0.34, '1.48s')} />
        <rect className="splash-s" x="66.4" y="52.4" width="3.90" height="3.90" style={v(0.55, '1.51s')} />
        <rect className="splash-s" x="71.7" y="52.4" width="3.90" height="3.90" style={v(0.24, '1.54s')} />
        <rect className="splash-s" x="76.9" y="52.4" width="3.90" height="3.90" style={v(0.44, '1.58s')} />
        <rect className="splash-s" x="82.2" y="52.4" width="3.90" height="3.90" style={v(0.16, '1.61s')} />
        <rect className="splash-s" x="19.2" y="57.7" width="3.90" height="3.90" style={v(0.47, '1.23s')} />
        <rect className="splash-s" x="24.4" y="57.7" width="3.90" height="3.90" style={v(0.39, '1.27s')} />
        <rect className="splash-s" x="29.7" y="57.7" width="3.90" height="3.90" style={v(0.43, '1.30s')} />
        <rect className="splash-s" x="34.9" y="57.7" width="3.90" height="3.90" style={v(0.75, '1.33s')} />
        <rect className="splash-s" x="40.2" y="57.7" width="3.90" height="3.90" style={v(0.67, '1.37s')} />
        <rect className="splash-s" x="45.4" y="57.7" width="3.90" height="3.90" style={v(0.43, '1.41s')} />
        <rect className="splash-s" x="50.7" y="57.7" width="3.90" height="3.90" style={v(0.68, '1.44s')} />
        <rect className="splash-s" x="55.9" y="57.7" width="3.90" height="3.90" style={v(0.35, '1.48s')} />
        <rect className="splash-s" x="61.2" y="57.7" width="3.90" height="3.90" style={v(0.40, '1.51s')} />
        <rect className="splash-s" x="66.4" y="57.7" width="3.90" height="3.90" style={v(0.58, '1.54s')} />
        <rect className="splash-s" x="71.7" y="57.7" width="3.90" height="3.90" style={v(0.45, '1.58s')} />
        <rect className="splash-s" x="76.9" y="57.7" width="3.90" height="3.90" style={v(0.17, '1.61s')} />
        <rect className="splash-s" x="82.2" y="57.7" width="3.90" height="3.90" style={v(0.53, '1.65s')} />
        <rect className="splash-s" x="19.2" y="62.9" width="3.90" height="3.90" style={v(0.34, '1.27s')} />
        <rect className="splash-s" x="24.4" y="62.9" width="3.90" height="3.90" style={v(0.37, '1.30s')} />
        <rect className="splash-s" x="29.7" y="62.9" width="3.90" height="3.90" style={v(0.62, '1.33s')} />
        <rect className="splash-s" x="34.9" y="62.9" width="3.90" height="3.90" style={v(0.42, '1.37s')} />
        <rect className="splash-s" x="40.2" y="62.9" width="3.90" height="3.90" style={v(0.40, '1.41s')} />
        <rect className="splash-s" x="45.4" y="62.9" width="3.90" height="3.90" style={v(0.29, '1.44s')} />
        <rect className="splash-s" x="50.7" y="62.9" width="3.90" height="3.90" style={v(0.28, '1.48s')} />
        <rect className="splash-s" x="55.9" y="62.9" width="3.90" height="3.90" style={v(0.48, '1.51s')} />
        <rect className="splash-s" x="61.2" y="62.9" width="3.90" height="3.90" style={v(0.30, '1.54s')} />
        <rect className="splash-s" x="66.4" y="62.9" width="3.90" height="3.90" style={v(0.44, '1.58s')} />
        <rect className="splash-s" x="71.7" y="62.9" width="3.90" height="3.90" style={v(0.30, '1.61s')} />
        <rect className="splash-s" x="76.9" y="62.9" width="3.90" height="3.90" style={v(0.31, '1.65s')} />
        <rect className="splash-s" x="82.2" y="62.9" width="3.90" height="3.90" style={v(0.50, '1.69s')} />
        <rect className="splash-s" x="19.2" y="68.2" width="3.90" height="3.90" style={v(0.42, '1.30s')} />
        <rect className="splash-s" x="24.4" y="68.2" width="3.90" height="3.90" style={v(0.48, '1.33s')} />
        <rect className="splash-s" x="29.7" y="68.2" width="3.90" height="3.90" style={v(0.62, '1.37s')} />
        <rect className="splash-s" x="34.9" y="68.2" width="3.90" height="3.90" style={v(0.31, '1.41s')} />
        <rect className="splash-s" x="40.2" y="68.2" width="3.90" height="3.90" style={v(0.30, '1.44s')} />
        <rect className="splash-s" x="45.4" y="68.2" width="3.90" height="3.90" style={v(0.63, '1.48s')} />
        <rect className="splash-s" x="50.7" y="68.2" width="3.90" height="3.90" style={v(0.57, '1.51s')} />
        <rect className="splash-s" x="55.9" y="68.2" width="3.90" height="3.90" style={v(0.30, '1.54s')} />
        <rect className="splash-s" x="61.2" y="68.2" width="3.90" height="3.90" style={v(0.25, '1.58s')} />
        <rect className="splash-s" x="66.4" y="68.2" width="3.90" height="3.90" style={v(0.47, '1.61s')} />
        <rect className="splash-s" x="71.7" y="68.2" width="3.90" height="3.90" style={v(0.53, '1.65s')} />
        <rect className="splash-s" x="76.9" y="68.2" width="3.90" height="3.90" style={v(0.16, '1.69s')} />
        <rect className="splash-s" x="82.2" y="68.2" width="3.90" height="3.90" style={v(0.47, '1.72s')} />
        <rect className="splash-s" x="19.2" y="73.4" width="3.90" height="3.90" style={v(0.56, '1.33s')} />
        <rect className="splash-s" x="24.4" y="73.4" width="3.90" height="3.90" style={v(0.45, '1.37s')} />
        <rect className="splash-s" x="29.7" y="73.4" width="3.90" height="3.90" style={v(0.37, '1.41s')} />
        <rect className="splash-s" x="34.9" y="73.4" width="3.90" height="3.90" style={v(0.23, '1.44s')} />
        <rect className="splash-s" x="40.2" y="73.4" width="3.90" height="3.90" style={v(0.20, '1.48s')} />
        <rect className="splash-s" x="45.4" y="73.4" width="3.90" height="3.90" style={v(0.61, '1.51s')} />
        <rect className="splash-s" x="50.7" y="73.4" width="3.90" height="3.90" style={v(0.27, '1.54s')} />
        <rect className="splash-s" x="55.9" y="73.4" width="3.90" height="3.90" style={v(0.46, '1.58s')} />
        <rect className="splash-s" x="61.2" y="73.4" width="3.90" height="3.90" style={v(0.24, '1.61s')} />
        <rect className="splash-s" x="66.4" y="73.4" width="3.90" height="3.90" style={v(0.47, '1.65s')} />
        <rect className="splash-s" x="71.7" y="73.4" width="3.90" height="3.90" style={v(0.34, '1.69s')} />
        <rect className="splash-s" x="76.9" y="73.4" width="3.90" height="3.90" style={v(0.18, '1.72s')} />
        <rect className="splash-s" x="82.2" y="73.4" width="3.90" height="3.90" style={v(0.14, '1.75s')} />
        <rect className="splash-s" x="19.2" y="78.7" width="3.90" height="3.90" style={v(0.45, '1.37s')} />
        <rect className="splash-s" x="24.4" y="78.7" width="3.90" height="3.90" style={v(0.17, '1.41s')} />
        <rect className="splash-s" x="29.7" y="78.7" width="3.90" height="3.90" style={v(0.24, '1.44s')} />
        <rect className="splash-s" x="34.9" y="78.7" width="3.90" height="3.90" style={v(0.40, '1.48s')} />
        <rect className="splash-s" x="40.2" y="78.7" width="3.90" height="3.90" style={v(0.53, '1.51s')} />
        <rect className="splash-s" x="45.4" y="78.7" width="3.90" height="3.90" style={v(0.41, '1.54s')} />
        <rect className="splash-s" x="50.7" y="78.7" width="3.90" height="3.90" style={v(0.25, '1.58s')} />
        <rect className="splash-s" x="55.9" y="78.7" width="3.90" height="3.90" style={v(0.52, '1.61s')} />
        <rect className="splash-s" x="61.2" y="78.7" width="3.90" height="3.90" style={v(0.18, '1.65s')} />
        <rect className="splash-s" x="66.4" y="78.7" width="3.90" height="3.90" style={v(0.14, '1.69s')} />
        <rect className="splash-s" x="71.7" y="78.7" width="3.90" height="3.90" style={v(0.16, '1.72s')} />
        <rect className="splash-s" x="76.9" y="78.7" width="3.90" height="3.90" style={v(0.22, '1.75s')} />
        <rect className="splash-s" x="82.2" y="78.7" width="3.90" height="3.90" style={v(0.14, '1.79s')} />
        <rect className="splash-scan" x="10" y="0" width="80" height="14" fill={`url(#${uid}-igs)`} />
      </g>
    </svg>
  )
}

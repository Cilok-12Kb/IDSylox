/**
 * Single source of truth for attack-class colors. Used by charts, badges, dots and
 * (via tailwind.config.ts) the `cls-*` utilities. Keep this file dependency-free:
 * Tailwind's Node-side config imports it.
 */
export const classColors = {
  Benign: '#34D399',
  Exploits: '#EF4444',
  Fuzzers: '#FBBF24',
  Generic: '#818CF8',
  Reconnaissance: '#2DD4BF',
  DoS: '#FB923C',
  Analysis: '#F472B6',
  Backdoor: '#D946EF',
  Shellcode: '#F43F5E',
  Worms: '#A3E635',
} as const

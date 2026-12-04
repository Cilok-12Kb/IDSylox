import type { AttackClass, Severity } from '../types'

export const LAB = {
  kali: '192.168.56.101',
  ubuntu: '192.168.56.102',
  windows: '192.168.56.1',
  sensor: '192.168.56.10',
  workstation: '192.168.56.110',
} as const

export type AttackOnly = Exclude<AttackClass, 'Benign'>

export const SEVERITY_BY_CLASS: Record<AttackOnly, Severity> = {
  Exploits: 'critical',
  Shellcode: 'critical',
  Backdoor: 'critical',
  Worms: 'critical',
  DoS: 'high',
  Analysis: 'medium',
  Fuzzers: 'medium',
  Generic: 'medium',
  Reconnaissance: 'low',
}

export const MITRE: Record<AttackOnly, { id: string; name: string }[]> = {
  Exploits: [{ id: 'T1190', name: 'Exploit Public-Facing Application' }],
  Shellcode: [{ id: 'T1059', name: 'Command and Scripting Interpreter' }],
  Backdoor: [{ id: 'T1543', name: 'Create or Modify System Process' }],
  Worms: [{ id: 'T1210', name: 'Exploitation of Remote Services' }],
  DoS: [{ id: 'T1498', name: 'Network Denial of Service' }],
  Analysis: [{ id: 'T1595', name: 'Active Scanning' }],
  Fuzzers: [{ id: 'T1499', name: 'Endpoint Denial of Service' }],
  Generic: [{ id: 'T1110', name: 'Brute Force' }],
  Reconnaissance: [{ id: 'T1046', name: 'Network Service Discovery' }],
}

export const ATTACK_PORTS: Record<AttackOnly, number[]> = {
  Exploits: [80, 443, 445, 21],
  Shellcode: [4444, 8080, 1337],
  Backdoor: [31337, 4444, 6667],
  Worms: [445, 139, 135],
  DoS: [80, 443, 53],
  Analysis: [22, 80, 8080],
  Fuzzers: [80, 21, 25],
  Generic: [22, 3389, 443],
  Reconnaissance: [22, 80, 443, 3306, 8080, 21],
}

export const L7: Record<number, string> = {
  80: 'HTTP',
  443: 'TLS',
  22: 'SSH',
  21: 'FTP',
  25: 'SMTP',
  53: 'DNS',
  445: 'SMB',
  139: 'NetBIOS',
  3389: 'RDP',
  3306: 'MySQL',
}

export const ATTACK_WEIGHTS: Record<AttackOnly, number> = {
  Exploits: 22,
  Fuzzers: 16,
  Generic: 14,
  Reconnaissance: 18,
  DoS: 14,
  Analysis: 6,
  Backdoor: 4,
  Shellcode: 4,
  Worms: 2,
}

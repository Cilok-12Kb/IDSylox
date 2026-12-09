"""Konstanta lab (port dari Frontend/src/mocks/lab.ts). Jaringan lab: 192.168.56.0/24."""

from __future__ import annotations

LAB = {
    "kali": "192.168.56.101",
    "ubuntu": "192.168.56.102",
    "windows": "192.168.56.1",
    "sensor": "192.168.56.10",
    "workstation": "192.168.56.110",
}

SEVERITY_BY_CLASS: dict[str, str] = {
    "Exploits": "critical",
    "Shellcode": "critical",
    "Backdoor": "critical",
    "Worms": "critical",
    "DoS": "high",
    "Analysis": "medium",
    "Fuzzers": "medium",
    "Generic": "medium",
    "Reconnaissance": "low",
}

MITRE: dict[str, list[dict[str, str]]] = {
    "Exploits": [{"id": "T1190", "name": "Exploit Public-Facing Application"}],
    "Shellcode": [{"id": "T1059", "name": "Command and Scripting Interpreter"}],
    "Backdoor": [{"id": "T1543", "name": "Create or Modify System Process"}],
    "Worms": [{"id": "T1210", "name": "Exploitation of Remote Services"}],
    "DoS": [{"id": "T1498", "name": "Network Denial of Service"}],
    "Analysis": [{"id": "T1595", "name": "Active Scanning"}],
    "Fuzzers": [{"id": "T1499", "name": "Endpoint Denial of Service"}],
    "Generic": [{"id": "T1110", "name": "Brute Force"}],
    "Reconnaissance": [{"id": "T1046", "name": "Network Service Discovery"}],
}

ATTACK_PORTS: dict[str, list[int]] = {
    "Exploits": [80, 443, 445, 21],
    "Shellcode": [4444, 8080, 1337],
    "Backdoor": [31337, 4444, 6667],
    "Worms": [445, 139, 135],
    "DoS": [80, 443, 53],
    "Analysis": [22, 80, 8080],
    "Fuzzers": [80, 21, 25],
    "Generic": [22, 3389, 443],
    "Reconnaissance": [22, 80, 443, 3306, 8080, 21],
}

L7: dict[int, str] = {
    80: "HTTP",
    443: "TLS",
    22: "SSH",
    21: "FTP",
    25: "SMTP",
    53: "DNS",
    445: "SMB",
    139: "NetBIOS",
    3389: "RDP",
    3306: "MySQL",
}

ATTACK_WEIGHTS: dict[str, int] = {
    "Exploits": 22,
    "Fuzzers": 16,
    "Generic": 14,
    "Reconnaissance": 18,
    "DoS": 14,
    "Analysis": 6,
    "Backdoor": 4,
    "Shellcode": 4,
    "Worms": 2,
}

INTERFACE_OPTIONS = [
    {"id": "vboxnet0", "label": "Host-only adapter · 192.168.56.0/24 (lab)"},
    {"id": "eth0", "label": "Ethernet · LAN"},
    {"id": "lo", "label": "Loopback"},
]

RAW_FEATURES = [
    "IN_BYTES",
    "OUT_BYTES",
    "IN_PKTS",
    "OUT_PKTS",
    "FLOW_DURATION_MILLISECONDS",
    "L4_DST_PORT",
    "L4_SRC_PORT",
    "PROTOCOL",
    "TCP_FLAGS",
    "L7_PROTO",
    "MIN_TTL",
    "MAX_TTL",
    "LONGEST_FLOW_PKT",
    "SHORTEST_FLOW_PKT",
    "SRC_TO_DST_SECOND_BYTES",
    "DST_TO_SRC_SECOND_BYTES",
    "RETRANSMITTED_IN_PKTS",
    "NUM_PKTS_UP_TO_128_BYTES",
    "TCP_WIN_MAX_IN",
    "DNS_QUERY_TYPE",
]

RAW_FEATURE_RANGE: dict[str, int] = {
    "MIN_TTL": 64,
    "MAX_TTL": 128,
    "LONGEST_FLOW_PKT": 1500,
    "SHORTEST_FLOW_PKT": 60,
    "SRC_TO_DST_SECOND_BYTES": 90000,
    "DST_TO_SRC_SECOND_BYTES": 90000,
    "RETRANSMITTED_IN_PKTS": 6,
    "NUM_PKTS_UP_TO_128_BYTES": 40,
    "TCP_WIN_MAX_IN": 65535,
    "DNS_QUERY_TYPE": 28,
}

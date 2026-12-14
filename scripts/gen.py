#!/usr/bin/env python3
"""Generate config.yaml: JP TCP VPN Gate pool merged behind a Worker front.

The front host and UUID are written as placeholders (__FRONT_HOST__ /
__FRONT_UUID__); the Cloudflare Worker substitutes the real values when it
serves the subscription, so no credential ever lands in this public repo.

Data source: GeorgeXie2333/vpngate-list-mirror (latest.json pins a commit;
the CSV is fetched from jsDelivr at that commit and SHA-256 verified).
On any failure this exits non-zero and leaves the previous config.yaml
untouched.
"""
import hashlib
import json
import os
import subprocess
import sys
import urllib.request

import yaml

MIRROR_LATEST = (
    "https://raw.githubusercontent.com/GeorgeXie2333/vpngate-list-mirror/main/latest.json"
)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "jp-node-sub-gen"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def main():
    latest = json.loads(fetch(MIRROR_LATEST))
    commit = latest["data_commit"]
    want_sha = latest["files"]["data/vpngate.csv"]["sha256"]
    csv_bytes = fetch(
        f"https://cdn.jsdelivr.net/gh/GeorgeXie2333/vpngate-list-mirror@{commit}/data/vpngate.csv"
    )
    got_sha = hashlib.sha256(csv_bytes).hexdigest()
    if got_sha != want_sha:
        print(f"sha256 mismatch: got {got_sha}, want {want_sha}", file=sys.stderr)
        return 1
    csv_path = os.path.join(ROOT, "vpngate.csv")
    with open(csv_path, "wb") as f:
        f.write(csv_bytes)
    print(f"snapshot {latest.get('fetched_at')} commit {commit[:12]} sha256 ok")

    pool_path = os.path.join(ROOT, "pool.yaml")
    r = subprocess.run(
        [
            sys.executable,
            os.path.join(ROOT, "scripts", "build_clash.py"),
            "--country", "JP",
            "--tcp-only",
            "--top-n", "20",
            "--min-main", "5",
            "--no-ur",
            "--csv", csv_path,
            "--out", pool_path,
        ],
        capture_output=True,
        text=True,
    )
    sys.stderr.write(r.stderr)
    if r.returncode != 0:
        print("build_clash failed", file=sys.stderr)
        return 1

    pool = yaml.safe_load(open(pool_path, encoding="utf-8"))
    nodes = []
    for p in pool["proxies"]:
        q = dict(p)
        q["dialer-proxy"] = "FRONT"
        nodes.append(q)
    vol = [p["name"] for p in nodes if "pubvpn" not in p["name"]]
    pub = [p["name"] for p in nodes if "pubvpn" in p["name"]]
    names = [p["name"] for p in nodes]
    if not vol:
        print("no volunteer nodes in pool; keeping previous config", file=sys.stderr)
        return 1
    front = {
        "name": "FRONT", "type": "vless", "server": "__FRONT_HOST__", "port": 443,
        "uuid": "__FRONT_UUID__", "tls": True, "servername": "__FRONT_HOST__",
        "network": "ws", "udp": False,
        "ws-opts": {"path": "/", "headers": {"Host": "__FRONT_HOST__"}},
    }
    groups = [
        {"name": "家宽出口", "type": "url-test",
         "url": "https://1.1.1.1/cdn-cgi/trace", "expected-status": 200,
         "interval": 180, "tolerance": 50, "lazy": False, "proxies": vol},
    ]
    fallback_chain = ["家宽出口"]
    if pub:
        groups.append(
            {"name": "备胎-JP", "type": "url-test",
             "url": "https://1.1.1.1/cdn-cgi/trace", "expected-status": 200,
             "interval": 300, "tolerance": 50, "lazy": False, "proxies": pub})
        fallback_chain.append("备胎-JP")
    fallback_chain.append("REJECT")
    groups.append(
        {"name": "自动切换", "type": "fallback",
         "url": "https://1.1.1.1/cdn-cgi/trace", "expected-status": 200,
         "interval": 180, "lazy": False, "proxies": fallback_chain})
    groups.append(
        {"name": "节点选择", "type": "select",
         "proxies": ["自动切换", "家宽出口"] + (["备胎-JP"] if pub else []) + names})
    cfg = {
        "mixed-port": 7890, "mode": "rule", "log-level": "info", "ipv6": False,
        "dns": {
            "enable": True, "ipv6": False, "enhanced-mode": "fake-ip",
            "fake-ip-range": "198.18.0.1/16",
            "nameserver": ["https://8.8.8.8/dns-query#家宽出口",
                           "https://1.1.1.1/dns-query#家宽出口"],
            "default-nameserver": ["223.5.5.5"],
            "proxy-server-nameserver": ["https://dns.alidns.com/dns-query", "223.5.5.5"],
        },
        "proxies": [front] + nodes,
        "proxy-groups": groups,
        "rules": ["MATCH,节点选择"],
    }
    assert "FRONT" not in names
    for g in cfg["proxy-groups"]:
        assert "FRONT" not in g["proxies"], "FRONT must not be in any group"

    out_path = os.path.join(ROOT, "config.yaml")
    tmp_path = out_path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(cfg, f, allow_unicode=True, sort_keys=False)
    os.replace(tmp_path, out_path)
    print(f"wrote config.yaml: {len(vol)} volunteer + {len(pub)} spare nodes")
    return 0


if __name__ == "__main__":
    sys.exit(main())

# jp-node-sub

Auto-generated Clash (Mihomo) config: Japanese TCP VPN Gate volunteer nodes
(home-broadband exits) plus Tsukuba public-vpn spares, all dialed through a
Cloudflare Worker front.

- `scripts/gen.py` rebuilds `config.yaml` from the
  [vpngate-list-mirror](https://github.com/GeorgeXie2333/vpngate-list-mirror)
  snapshot (SHA-256 verified) every 3 hours via GitHub Actions.
- `scripts/build_clash.py` is from
  [erick-hj010/vpngate-auto-sub](https://github.com/erick-hj010/vpngate-auto-sub)
  (MIT).
- The front host and UUID in `config.yaml` are placeholders
  (`__FRONT_HOST__` / `__FRONT_UUID__`). The real values live only in the
  Cloudflare Worker, which substitutes them when serving the subscription.

Note: VPN Gate volunteer nodes can see destination addresses of traffic
through them. Use for region-locked content and price checks only; never
route important accounts or payments through these exits.

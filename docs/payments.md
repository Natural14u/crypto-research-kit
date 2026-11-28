# Payment instructions

Payments are accepted by direct stablecoin transfer to the addresses below. There is no checkout
service, no custodial account and no automatic invoice. Reconciliation is manual and takes place in
the intake issue.

## Accepted assets

| Network | Asset | Token contract / mint | Receiving address |
|---|---|---|---|
| Solana | USDC (Circle) | `EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v` | `HURvQP1nCs93eGZn9JvsUch7M2wjMKL6GkyXvkr7JrXp` |
| Solana | USDT (Tether) | `Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB` | `HURvQP1nCs93eGZn9JvsUch7M2wjMKL6GkyXvkr7JrXp` |
| Arbitrum One | USDC (native, Circle) | `0xaf88d065e77c8cC2239327C5EDb3A432268e5831` | `0x5e9f148B16014E831D3DbFCEC7b7EAF36f8C0A33` |

Send only an asset listed in the table, on its listed network, to its listed address. The amount is
the agreed invoice total in USD, paid in that stablecoin. Do not send any other token and do not use
any other network.

### Not accepted

- **USDT / USD₮0 on Arbitrum One.** The Arbitrum USDT contract `0xFd086bC7CD5C481DCC9C85ebE478A1C0b69FCbb9`
  is USD₮0, backed 1:1 by USDT on Ethereum. On Arbitrum we accept **native USDC only**.
- Bridged USDC.e on Arbitrum (`0xFF970A61A04b1cA14834A43f5dE4533eBDDB5CC8`) and any other
  bridged or wrapped variant.
- Assets sent on Ethereum, Base, Tron, BNB Chain, Polygon, or any network not in the table.
- NFTs, tokens with a different contract or mint, and unsolicited partial payments.

Token identifiers can be checked against issuer sources:
[Circle's USDC contract addresses](https://developers.circle.com/stablecoins/usdc-contract-addresses.md)
and [Tether's supported protocols](https://tether.to/en/supported-protocols).
The Arbitrum USD₮0 deployment is documented in
[USDT0 deployments](https://docs.usdt0.to/technical-documentation/deployments) and is excluded above
by owner decision.

## How to pay and confirm

1. Open the [validation audit intake](https://github.com/Natural14u/crypto-research-kit/issues/new?template=validation-audit.yml)
   or the [cockpit intake](https://github.com/Natural14u/crypto-research-kit/issues/new?template=cockpit-setup.yml)
   and get the scope, price and invoice amount confirmed by reply.
2. Send the agreed amount in an accepted asset on the matching network to the address in the table.
3. Comment on the same issue with: **network, token, amount sent, sending address, and transaction
   hash or signature**. These fields are also in both issue forms.
4. We verify the transfer on-chain and reply in the issue. Work starts only after scope and payment
   are confirmed.

If you have already paid before opening an issue, open the intake issue anyway and include the
transaction hash. No screenshot or attachment is needed.

A read-only watcher also checks the chains and posts a detection comment on the matching issue. Its
comment is a notification, not a confirmation: the owner still verifies the transfer.

## Automatic monitoring

[`.github/workflows/payment-watch.yml`](../.github/workflows/payment-watch.yml) runs
`scripts/watch_payments.py` every 10 minutes.

- **Arbitrum One:** `eth_getLogs` filtered to the native USDC contract and the published receiving
  address, read only after a confirmation window.
- **Solana:** `getSignaturesForAddress` plus `getTransaction` with `encoding: jsonParsed`, accepting
  only finalized balance increases for the USDC or USDT mint at the published address.
- Matches are deduplicated by transaction hash. Scan state lives in a GitHub Actions cache, not in
  a repository commit, and the workflow needs no wallet key or signing capability.
- The workflow comments only when exactly one open `[Audit intake]` or `[Cockpit intake]` issue
  matches the transaction hash or its payment fields. Ambiguous or unmatched transfers are logged,
  not guessed.

**Limits:** detection is not confirmation. The watcher never marks an invoice paid, never releases
work, and cannot reverse or refund a payment. Public RPC endpoints can throttle; repository
variables `SOLANA_RPC_URL` and `ARBITRUM_RPC_URL` can override them with a paid endpoint, with any
credential kept in GitHub Secrets rather than in this repository. Scheduled workflows may pause
after prolonged repository inactivity.

To run it by hand: **Actions → Payment watch → Run workflow**. To scan locally without posting or
writing state, run `python3 scripts/watch_payments.py --dry-run`.

## Safety

- Never send a seed phrase, private key, keystore file or exchange credentials. We will never ask
  for them.
- Verify the address from this page or the [source repository](https://github.com/Natural14u/crypto-research-kit)
  every time. Do not trust an address pasted by a third party in a direct message.
- A payment sent to the wrong network, wrong token or wrong address cannot be recovered or refunded
  by us. Check the network selection in your wallet before confirming.
- These are direct wallet transfers: no card processing, no chargeback and no custodial service.
- Payment buys research validation or a documented cockpit package. It does not buy trading
  signals, order execution or a promise of returns.

## Address provenance

- The Arbitrum One address was confirmed by the owner on 2026-11-28 as the checksummed EVM address
  already used in local scripts and browser bookmarks.
- The Solana address was supplied by the owner on 2026-11-28 and decodes to a 32-byte Solana public
  key. Both address strings are copied verbatim into the landing page.

# Cache-first static architecture

Heat Brief PHX must show FortyGuard heat intelligence to visitors without spending visitor credits or exposing the API key. All FortyGuard requests live in a re-runnable Python pipeline that keys requests canonically, reuses committed responses in `data/`, and calls the API only on a cache miss; the Next.js frontend is a static export that reads only committed cached artifacts and has no server runtime.

## Considered Options

- **Runtime server proxy calling FortyGuard per visitor** — every visit would spend credits, require a server and key management, and couple site uptime to the upstream API.
- **Fetching fresh data on every deployment build** — deployments would be nondeterministic and could re-charge unchanged requests; the committed cache keeps spending auditable and builds reproducible.

## Consequences

- Visitors get one precomputed AOI, Study Date, and Site set; there is no live refresh or user-chosen location without a new pipeline run and deployment.
- The site makes zero runtime FortyGuard calls and the API key never enters the repo or client bundle; cached public response data is committed under `data/`.

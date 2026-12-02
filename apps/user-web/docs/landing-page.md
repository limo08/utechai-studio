# Product introduction page (`/index.html`)

UTECH Studio ships a standalone, framework-free product introduction page for
the public web entry point. It is intentionally independent from the Vue SPA so
the page can stay a simple static module.

## URLs

| URL | What it serves |
| --- | --- |
| `https://studio.utechai.com/index.html` | This introduction page |
| `https://studio.utechai.com/` | Employee workspace (the Vue SPA) |
| `https://studio.utechai.com/admin` | Admin console |
| `https://studio.utechai.com/welcome` | 302 redirect to `/index.html` |

The employee CTA points at `/`, so it opens the workspace. The landing page is
deliberately **not** served at `/`; otherwise the employee CTA would loop back to
the introduction page.

## Files

Everything lives in `apps/user-web/public/landing/` and is copied verbatim by
Vite into `dist/landing/`:

- `index.html` — the page itself
- `styles.css` — self-contained styles (no external fonts or CDNs)
- `landing.js` — mobile navigation, sticky header, scroll reveal
- `logo.png` — brand mark
- `dsh-utech-responsibilities-zh-cn.png` — DSH/UTECH responsibility diagram

All asset references use absolute `/landing/...` paths because the document is
served at `/index.html`, not `/landing/index.html`.

The page is intentionally framework-free, so its Chinese copy lives directly in
`index.html` rather than in the SPA locale catalog. Keep identifiers, comments
and asset names in English, consistent with the user-web code rules.

## Content structure

The page leads with enterprise adoption blockers — permission control, data
isolation and responsiveness — instead of a generic capability list. Keep the
anchors stable when editing navigation or the footer:

| Anchor | What it explains |
| --- | --- |
| `#challenges` | The four blockers: knowledge overreach, coarse permissions, shared data, slow response |
| `#permissions` | The permission matrix, department/directory ACL, deny-over-allow, field masking, audit |
| `#isolation` | Tenant/session/file/sandbox isolation and streaming/scheduling behavior |
| `#features` | The enterprise control plane plus the DSH product base |
| `#roles` | Employee and administrator entry points |
| `#architecture` | DSH vs UTECH responsibility split |

When describing access control, distinguish what ships in this repository from
what the enterprise extension package provides. The matrix footer and the
README's community/enterprise comparison are the source of truth:

- Community edition: tenant isolation (`main_id`), position-role capability
  gating, session ownership/sharing, personal file spaces and sandbox isolation.
- Enterprise extension: department/role/user knowledge ACL, field-level
  masking, SSO, access approvals and policy export.

Do not add a claim about a capability without checking the corresponding
backend module (for example `app/governance/position_policy.py` or
`extensions/knowledge_acl/README.md`).

## Gateway wiring

The gateway intercepts the exact `/index.html` path and proxies it to the
user-web container. The same rules exist in both templates:

- `deploy/docker/nginx.conf` (default Compose deployment)
- `deploy/docker/nginx.prod.conf` (host-TLS production deployment)

```nginx
location = /index.html {
    proxy_pass http://user-web/landing/index.html;
    ...
}

location = /welcome {
    return 302 /index.html;
}
```

The exact-match location keeps SPA deep links working: only a literal
`/index.html` request is replaced, while `/` and every other route still proxy
to the user-web SPA.

Source mode has no gateway, so `vite.config.ts` adds the matching dev route:
requests for `/index.html` are rewritten to `/landing/index.html`, and
`/welcome` redirects to `/index.html`. Restart `dev.sh` / `dev_dsh.sh` after
changing the config.

## Deployment

- The page ships inside the **user-web** image (`apps/user-web/**` is a release
  input), so publish or rebuild that image before enabling the route.
- The gateway configs are bind-mounted from the host in Compose. Pull the updated
  `deploy/docker/nginx.conf` / `nginx.prod.conf` and restart the gateway.
- Until a user-web image containing `dist/landing/` is running, the gateway
  route returns 404 for `/landing/index.html`.

## Preview

- Source development: `http://localhost:3000/index.html` (the Vite dev route
  mirrors the gateway). `http://localhost:3000/landing/index.html` also works.
- Full stack: `http://localhost:3000/index.html` after starting the Compose
  stack.

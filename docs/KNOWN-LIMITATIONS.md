# Known Limitations

- Remote repository `Mahakal777-art/marathi-design-studio` is reachable and writable by the connected GitHub integration, but the project source/history has not been imported.
- The connected GitHub toolset exposes Contents/Git Database operations, but no raw Git push or binary bundle upload action. `create_commit` does not accept original author/committer metadata needed to recreate existing commit IDs. The local runtime also has no GitHub token/`gh` CLI and cannot resolve `github.com` from its network environment.
- Consequently, the original bundle cannot currently be published while preserving its original Git commit objects and IDs. GitHub Actions cannot run the project workflow until it is published.
- Local Playwright navigation is blocked by the managed browser policy (`net::ERR_BLOCKED_BY_ADMINISTRATOR`). It was not bypassed. A GitHub-hosted runner is required.
- TinyFish is not available in the connected toolset.
- A001–A127 is not certified: 25 PASS, 0 FAIL, 102 BLOCKED, 0 NOT RUN.
- Production deployment has not been performed. This package is prepared only; deployment requires separate authorization.

# V1 Static Release

Deploy only the static V1 poster maker to the dedicated Pages project `marathi-design-studio`; Cloudflare Pages retains the previous production deployment.

Rollback: in Cloudflare Pages, open `marathi-design-studio` → Deployments → select the previous successful production deployment → **Rollback to this deployment**.

CLI rollback: `wrangler pages deployment list --project-name marathi-design-studio`, then `wrangler pages deployment rollback <DEPLOYMENT_ID> --project-name marathi-design-studio`.

The release workflow does not modify DNS, custom domains, Workers, D1, queues, the old preview project, or `main`.

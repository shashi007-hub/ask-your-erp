# 10 — Deployment

Two setups. **Use the small server**: it costs about €6–10 a month. The AWS design further down is a sketch of how the
same app would run at company scale; it was never applied.

## Small server (`docker-compose.prod.yml`)

```
visitor --https--> web (Caddy: Angular files, /api proxy) --> backend --> app-db, odoo-db
                   only public container                      \-> LLM API  (network without internet)
```

Visitors need no login: each gets a private guest account that is deleted, with its questions, after about 7 days.
The owner logs in at `/login` as `admin` to change the budget.

**You need:** an Ubuntu 24.04 server with 8 GB RAM, and a domain or free subdomain with an A record for its IPv4
address. Do not add an AAAA (IPv6) record: Docker hides IPv6 visitors' addresses, so they would all share one rate
limit. The steps use Contabo; any provider that gives you SSH access works the same way.

### 1. Server (Contabo)

1. Order **Cloud VPS 4** (4 cores, 8 GB): about €6–7 a month on a 1-month term plus a setup fee of about €2, less on
   a longer term (December 2026, check the order page). Image: **Ubuntu 24.04**, without a control panel.
2. If the order form offers it, add your computer's public key (`cat ~/.ssh/id_ed25519.pub`). Otherwise choose a long
   random password.
3. Contabo emails the IP address. The user is `root`, unless the control panel shows another default user.
4. If you chose a password, copy your key over; `setup-server.sh` turns passwords off:
   `ssh-copy-id -i ~/.ssh/id_ed25519.pub root@<ip>`

### 2. Domain

Point an A record at the server's IP. Free option: a subdomain from https://www.duckdns.org.

### 3. Set up the server

On your own computer, make a key only for deployments, and print its public half:

```bash
ssh-keygen -t ed25519 -N '' -C deploy -f ~/.ssh/ask-erp-deploy && cat ~/.ssh/ask-erp-deploy.pub
```

On the server (`ssh root@<ip>`):

```bash
apt-get update && apt-get install -y git
git clone https://github.com/shashi007-hub/ask-your-erp.git /opt/ask-your-erp && cd /opt/ask-your-erp
infra/prod/setup-server.sh "<the public key printed above>"
```

The script installs Docker, turns off password logins and creates the user `deploy`, whose key can run
`infra/prod/deploy.sh` and nothing else. Check in a second window that you can still log in. Then:

```bash
su - deploy
cd /opt/ask-your-erp
infra/prod/new-env.sh erp.example.com
nano .env.prod        # put your key in SARVAM_API_KEY
infra/prod/deploy.sh
```

The first start builds everything, loads the Odoo demo data and downloads the embedding model: allow 15–30 minutes.
Keep a copy of `.env.prod` in your password manager.

### 4. Load the schema index (once)

On your own computer, from the repository:

```bash
make cards-export
scp infra/snapshots/cards.sql.gz root@<ip>:/tmp/
```

On the server, as `deploy` in `/opt/ask-your-erp`:

```bash
gunzip -c /tmp/cards.sql.gz | docker compose -f docker-compose.prod.yml --env-file .env.prod exec -T app-db psql -U app -d app
docker compose -f docker-compose.prod.yml --env-file .env.prod restart backend
```

After about a minute, the Schema page on your site should say **522 cards**. (`"index":true` in `/api/health` only means
the backend is ready; it is also true without cards.)

### 5. Deploy on every push to main

`.github/workflows/deploy-server.yml` runs after `ci` passes on `main`. It is skipped until `DEPLOY_HOST` is set. On
your own computer, from the repository, after you have logged in to the server once:

```bash
gh api -X PUT repos/{owner}/{repo}/environments/production -F 'deployment_branch_policy[protected_branches]=false' -F 'deployment_branch_policy[custom_branch_policies]=true'
gh api repos/{owner}/{repo}/environments/production/deployment-branch-policies -f name=main
gh secret set DEPLOY_SSH_KEY --env production < ~/.ssh/ask-erp-deploy
ssh-keygen -F <ip> | grep -v '^#' | gh secret set DEPLOY_KNOWN_HOSTS --env production
gh variable set DEPLOY_SITE --body erp.example.com
gh variable set DEPLOY_HOST --body <ip>
gh workflow run deploy-server
```

- The first two commands make the key available to runs on `main` only.
- If the new version does not start, the server goes back to the previous one and the run fails. Database migrations
  are not undone, so keep them compatible with the version before.
- The site is down while the containers restart: about 15 seconds in a local test, longer on slower cores.
- A deployment finishes on the server even if the connection from GitHub drops.
- `.env.prod` stays on the server: GitHub never sees the Sarvam key or the passwords.

**Spend limits** are in `.env.prod`: `DAILY_BUDGET_INR` (hard cap, read at start) and `QUESTIONS_PER_DAY_PER_IP`.
`MONTHLY_BUDGET_INR` only sets the first value; change it later on the Spend page. Set a limit at the LLM provider too, if it has one.

**Update by hand:** `infra/prod/deploy.sh` on the server, as `deploy`. **After changing `.env.prod`:** the same command. **Do not** run `down -v`: it deletes the databases and certificates.
The local `docker-compose.yml` is for development only; never start it on a server.

## AWS design (sketch)

Status: a sketch, never applied to a real AWS account. Its two workflows only run when started by hand. `terraform validate` has not been run (Terraform is not
installed on the dev machine), so expect small fixes on the first `terraform plan`. Checked locally: the workflow YAML
parses, and `frontend/Dockerfile.prod` builds and serves `/healthz` and client-side routes.

## The shape

```
                         Route 53 (erp.example.com)
                                   │
                    ALB  :443 (ACM certificate, HTTP -> HTTPS redirect)
                     │ /api/*                     │ everything else
                     ▼                            ▼
        ECS Fargate: backend ×2         ECS Fargate: web ×2 (Caddy, static Angular)
         (FastAPI + bge-m3 embeddings)
                     │
                     ▼
        RDS Postgres 17 (private subnets, Multi-AZ optional)
          ├─ database `odoo`  (ERP data; backend uses read-only role erp_reader)
          └─ database `app`   (users, questions, llm_calls, pgvector)

   one-off ECS task: odoo-init  -> installs Odoo demo data into `odoo`, applies erp_reader
```

The Odoo web server is not deployed: the backend only reads the Odoo database. Odoo's image is used once, as a task,
to create that data.

## Who does what

| Piece | Job | Files |
| --- | --- | --- |
| Terraform | Creates the cloud: network, load balancer + TLS, RDS, ECR, ECS, secrets, IAM | `infra/terraform/*.tf` |
| `ci.yml` (existing) | Lint + tests on every push | `.github/workflows/ci.yml` |
| `deploy.yml` | After CI is green on `main`: build image, push to ECR, new ECS task definition revision, rolling update, smoke test | `.github/workflows/deploy.yml` |
| `terraform.yml` | `plan` on PRs touching `infra/terraform`; `apply` on merge after human approval | `.github/workflows/terraform.yml` |

## Security model

- **Network layers.** Internet reaches only the load balancer. Containers sit in private subnets and accept traffic only
  from the load balancer. RDS sits in database subnets with no internet route and accepts only the containers.
- **Secrets** live in AWS Secrets Manager (`erp-ask/app`), injected as env vars at task start. DB passwords are generated
  by Terraform; you set `SARVAM_API_KEY` and `DEMO_PASSWORD` by hand. Never in git, the task definition or logs.
- **No AWS keys in GitHub.** The deploy workflow proves its identity with OIDC. The role trusts only this repo's
  `production` environment and can only push to its two ECR repos and update ECS services.
- **Tasks have an empty IAM role.** The backend needs the database and the LLM API, not AWS.
- The existing app controls (read-only DB role, validator, rate limits) are unchanged; see `09-security.md`.

## How a deploy works

1. Push to `main`; CI runs.
2. `deploy.yml` builds `backend` and `web` images, tagged with the git SHA (ECR tags are immutable).
3. It fetches the live task definition, swaps in the new image tag, registers a new revision.
4. ECS starts new tasks, waits for the load balancer health check (`/api/health`), then drains the old ones.
   If new tasks keep failing, the circuit breaker rolls back automatically.
5. A smoke test calls `https://<domain>/api/health`.

The backend image runs `alembic upgrade head` at start, so migrations ride along with the rolling update.

## One-time setup

1. Create the S3 bucket named in `versions.tf` (versioning on). Create the Route 53 zone for your domain.
2. `cd infra/terraform && terraform init && terraform apply -var domain=erp.example.com -var hosted_zone_id=Z... -var github_repo=owner/repo`
3. In AWS Secrets Manager, edit `erp-ask/app` and set `SARVAM_API_KEY` and `DEMO_PASSWORD`.
4. Run the `odoo_init_command` from `terraform output` once to load the demo data (about 5 minutes).
5. GitHub > Settings: create environments `production` and `infrastructure` (add required reviewers).
   Variables: `AWS_REGION`, `AWS_DEPLOY_ROLE_ARN`, `ECR_REGISTRY`, `DOMAIN`, `HOSTED_ZONE_ID`, `AWS_TERRAFORM_ROLE_ARN`.
6. Run the `deploy` workflow manually once. The ECS services start with a placeholder `:bootstrap` image tag and stay
   unhealthy until this first deploy replaces it.

## Known gaps and risks

- Odoo on RDS: Odoo's installer creates Postgres extensions (`unaccent`, `pg_trgm`). RDS allows these for the admin
  role, but this is the likeliest thing to need a tweak on first run.
- The bge-m3 model downloads on every cold task start (no shared cache). Add EFS or bake it into the image to speed up scale-out.
- The role behind `AWS_TERRAFORM_ROLE_ARN` (broad: it creates IAM, VPC, RDS) is not defined here; create it by hand once.
- Rough cost, from memory, check current pricing: NAT gateway ~$35, ALB ~$22, RDS t4g.medium ~$55, backend Fargate
  2 tasks at 2 vCPU / 8 GB ~$150+, total a few hundred dollars a month. For a demo set backend `desired_count = 1`,
  or run the Compose setup on one VM instead.
- Single NAT gateway and a single-AZ database are single points of failure; flip `single_nat_gateway` and `multi_az` for HA.

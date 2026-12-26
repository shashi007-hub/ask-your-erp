.PHONY: bird-load bird-eval lsb-load lsb-eval up down logs ps lint test e2e backend-install frontend-install erp-snapshot erp-restore migrate \
	test-integration spike-usage api-gen eval eval-compare index \
	reranker-gguf reranker-gpu charts site site-usage site-serve cards-export

BACKEND := cd backend &&
# Angular needs the Node version in frontend/.nvmrc; nvm is optional (CI uses setup-node).
FRONTEND := cd frontend && { [ -s "$$HOME/.nvm/nvm.sh" ] && . "$$HOME/.nvm/nvm.sh" >/dev/null && nvm use >/dev/null || true; } &&
ENV_VALUE = $$(sed -n 's/^$(1)=//p' .env)
SNAPSHOT := infra/snapshots/odoo.dump
ERP_PG := docker compose exec -T odoo-db sh -c

up:            ## start the whole stack
	docker compose up -d --wait

down:          ## stop the stack (keeps volumes)
	docker compose down

logs:
	docker compose logs -f --tail=100

ps:
	docker compose ps

erp-snapshot:  ## dump the Odoo DB (with demo data) for fast resets
	mkdir -p infra/snapshots
	$(ERP_PG) 'pg_dump -U "$$POSTGRES_USER" -Fc odoo' > $(SNAPSHOT)
	@echo "saved $(SNAPSHOT)"

erp-restore:   ## reset the Odoo DB from the snapshot, then re-apply the read-only role
	docker compose stop odoo
	$(ERP_PG) 'dropdb -U "$$POSTGRES_USER" --if-exists --force odoo && createdb -U "$$POSTGRES_USER" odoo'
	$(ERP_PG) 'pg_restore -U "$$POSTGRES_USER" -d odoo --no-owner' < $(SNAPSHOT)
	docker compose run --rm odoo-init
	docker compose up -d odoo

APP_DB_HOST_URL = postgresql+psycopg://app:$$(sed -n 's/^APP_DB_PASSWORD=//p' .env)@localhost:5434/app

migrate:       ## apply app DB migrations from the host
	export APP_DATABASE_URL=$(APP_DB_HOST_URL) && $(BACKEND) uv run alembic upgrade head

spike-usage:   ## call each configured model once (real ₹, a few paise) and show llm_calls rows
	docker compose exec -T backend python -m erp_ask.spikes.usage_spike

backend-install:
	$(BACKEND) uv sync

frontend-install:
	$(FRONTEND) npm ci

api-gen:       ## regenerate the frontend API types from docs/openapi.yaml
	$(FRONTEND) npm run api:gen

lint:          ## ruff + mypy strict + ESLint
	$(BACKEND) uv run ruff check . && uv run ruff format --check . && uv run mypy
	$(FRONTEND) npx ng lint

test:          ## backend + frontend unit tests
	$(BACKEND) uv run pytest
	$(FRONTEND) npx ng test --watch=false

e2e:           ## Playwright against the compose stack, backend on the stub LLM; restores it afterwards
	LLM_PROVIDER=stub LOGIN_ATTEMPTS_PER_MINUTE=60 GUESTS_PER_HOUR_PER_IP=500 docker compose up -d --wait --force-recreate backend
	$(WAIT_INDEX)
	export DEMO_PASSWORD=$(call ENV_VALUE,DEMO_PASSWORD) \
	  E2E_BASE_URL=http://localhost:$${FRONTEND_PORT:-$(call ENV_VALUE,FRONTEND_PORT)} && \
	  $(FRONTEND) npx playwright test; status=$$?; \
	  cd .. && docker compose up -d --wait --force-recreate backend >/dev/null; exit $$status

demo-video:    ## record the showcase tour (real LLM, ~₹0.25) -> frontend/test-results/**/video.webm
	export DEMO_VIDEO=1 DEMO_PASSWORD=$(call ENV_VALUE,DEMO_PASSWORD) \
	  E2E_BASE_URL=http://localhost:$${FRONTEND_PORT:-$(call ENV_VALUE,FRONTEND_PORT)} && \
	  $(FRONTEND) npx playwright test e2e/demo.spec.ts

# The schema index (bge-m3) builds after /api/health first answers; questions need it.
WAIT_INDEX := until curl -sf localhost:8000/api/health | grep -q '"index":true'; do sleep 2; done

index:         ## build/refresh schema cards (LLM describes new/changed tables; ARGS=--no-describe is free)
	docker compose exec backend python -m erp_ask.indexing.cli $(ARGS)
	docker compose restart backend >/dev/null && $(WAIT_INDEX)

SUITE ?= own-erp
CONFIG ?= dense_names
RUNS ?= 3
SPLIT ?= all
eval:          ## run an eval suite in the backend container (real LLM, costs ₹): CONFIG=<config/pipelines name>
	docker compose exec backend python -m erp_ask.eval.cli run --suite $(SUITE) --config $(CONFIG) \
	  --runs $(RUNS) --split $(SPLIT)

# bge reranker on the Apple GPU for evals (Docker on macOS has no GPU). Needs `brew install llama.cpp`.
# Then: RERANKER_URL=http://host.docker.internal:8090 docker compose up -d backend
RERANK_GGUF ?= $(HOME)/models/bge-reranker/bge-reranker-v2-m3-Q8_0.gguf
reranker-gguf: ## download the bge-reranker GGUF (636 MB) used by reranker-gpu
	mkdir -p $(dir $(RERANK_GGUF)) && curl -fL -o $(RERANK_GGUF) \
	  https://huggingface.co/gpustack/bge-reranker-v2-m3-GGUF/resolve/main/bge-reranker-v2-m3-Q8_0.gguf

reranker-gpu:  ## serve bge-reranker on the host GPU (llama.cpp, port 8090), foreground
	llama-server -m $(RERANK_GGUF) --reranking --pooling rank -ngl 99 --host 127.0.0.1 --port 8090 \
	  -np 8 -c 32768 -b 4096 -ub 4096 --no-kv-unified

charts:        ## eval/results/*.json -> eval/results/charts/index.html (stdlib, runs on the host)
	PYTHONPATH=backend/src python3 -m erp_ask.eval.charts
	PYTHONPATH=backend/src python3 -m erp_ask.eval.story

site-usage:    ## snapshot app cost/latency aggregates + Odoo table names -> eval/results/app-usage.json
	docker compose exec -T app-db sh -c 'psql -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -tA' \
	  < eval/sql/app_usage.sql | python3 -m json.tool > eval/results/app-usage.json

bird-load:     ## BIRD Mini-Dev: 11 databases into odoo-db (read-only role) + one app DB each
	eval/bird/load_dbs.sh && eval/bird/make_app_dbs.sh
	docker compose exec backend python -m erp_ask.eval.bird.cli gold --release 2024

bird-eval:     ## BIRD Mini-Dev end to end (real LLM, ~₹50): app vs whole schema, hints on/off
	docker compose exec backend python -m erp_ask.eval.bird.cli run --release 2024 --concurrency 2
	$(BACKEND) uv run python -m erp_ask.eval.bird.report --release 2024

lsb-load:      ## LiveSQLBench-large: 18 databases into odoo-db (read-only role) + one app DB each, blind cards
	eval/livesqlbench/load_dbs.sh && eval/livesqlbench/make_app_dbs.sh
	docker compose exec backend python -m erp_ask.eval.livesqlbench.cli index

lsb-eval:      ## LiveSQLBench-large read-only tasks end to end (needs the emailed gold SQL in eval/data/external/livesqlbench-large/gt/)
	docker compose exec backend python -m erp_ask.eval.livesqlbench.cli gold
	docker compose exec backend python -m erp_ask.eval.livesqlbench.cli run --concurrency 2
	$(BACKEND) uv run python -m erp_ask.eval.livesqlbench.report

site:          ## eval/results -> site/data.json for the companion site (files only, no LLM)
	$(BACKEND) uv run python -m erp_ask.eval.site_data

site-serve:    ## preview the companion site at http://localhost:8765
	python3 -m http.server 8765 -d site

cards-export:  ## finished schema index -> infra/snapshots/cards.sql.gz, to copy to a server (docs/10-deployment.md)
	docker compose up -d --wait app-db
	docker compose exec -T app-db sh -c 'pg_dump -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" --data-only -t schema_cards' \
	  | gzip > infra/snapshots/cards.sql.gz

eval-compare:  ## rebuild eval/results/ablation.md from every result file
	docker compose exec backend sh -c 'python -m erp_ask.eval.cli compare /app/eval/results/*.json' \
	  > eval/results/ablation.md

test-integration:  ## tests that need the compose stack (security: read-only ERP role)
	$(BACKEND) uv run pytest -m integration

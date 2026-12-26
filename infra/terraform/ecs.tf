resource "aws_ecs_cluster" "main" {
  name = "erp-ask"
  setting {
    name  = "containerInsights"
    value = "enabled"
  }
}

resource "aws_cloudwatch_log_group" "logs" {
  for_each          = toset(["backend", "web", "odoo-init"])
  name              = "/erp-ask/${each.key}"
  retention_in_days = 30
}

locals {
  secret_keys = ["SESSION_SECRET", "SARVAM_API_KEY", "DEMO_PASSWORD", "APP_DATABASE_URL", "ERP_DB_READONLY_PASSWORD", "ERP_DB_ADMIN_PASSWORD"]
  # Pull one key out of the JSON secret: arn:...:secret:erp-ask/app:KEY::
  secrets = [for k in local.secret_keys : { name = k, valueFrom = "${aws_secretsmanager_secret.app.arn}:${k}::" }]

  # Non-secret settings (the same names as .env.example). Values come from config/*.yaml and defaults.
  backend_env = [for k, v in {
    ERP_DB_HOST              = aws_db_instance.main.address
    ERP_DB_PORT              = "5432"
    ERP_DB_NAME              = "odoo"
    ERP_DB_READONLY_USER     = "erp_reader"
    ERP_DB_ADMIN_USER        = "erp_admin"
    ERP_STATEMENT_TIMEOUT_MS = "10000"
    ERP_MAX_ROWS             = "1000"
    LLM_PROVIDER             = "sarvam"
    DEFAULT_PIPELINE         = "full_llmrerank"
    MODELS_CONFIG            = "/app/config/models.yaml"
    PRICING_CONFIG           = "/app/config/pricing.yaml"
    DEMO_USERNAME            = "demo"
    DEMO_IS_ADMIN            = "false"
    DAILY_BUDGET_INR         = "100"
    FORWARDED_ALLOW_IPS      = module.vpc.vpc_cidr_block # the load balancer, so rate limits see real IPs
    COOKIE_SECURE            = "true"
    FRONTEND_ORIGIN          = "https://${var.domain}"
    LOG_LEVEL                = "INFO"
  } : { name = k, value = v }]
}

# ---- backend: FastAPI + the embedding model ----
resource "aws_ecs_task_definition" "backend" {
  family                   = "erp-ask-backend"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = var.backend_cpu_memory.cpu
  memory                   = var.backend_cpu_memory.memory
  execution_role_arn       = aws_iam_role.task_execution.arn
  task_role_arn            = aws_iam_role.task.arn

  container_definitions = jsonencode([{
    name         = "backend"
    image        = "${aws_ecr_repository.repo["backend"].repository_url}:bootstrap" # CI replaces the tag on every deploy
    essential    = true
    portMappings = [{ containerPort = 8000 }]
    environment  = local.backend_env
    secrets      = local.secrets
    # The image's CMD runs `alembic upgrade head` and then uvicorn.
    healthCheck = {
      command     = ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health')"]
      startPeriod = 180 # first start downloads the embedding model
    }
    logConfiguration = {
      logDriver = "awslogs"
      options   = { awslogs-group = "/erp-ask/backend", awslogs-region = var.region, awslogs-stream-prefix = "ecs" }
    }
  }])
  lifecycle { ignore_changes = [container_definitions] } # the deploy workflow owns the image tag
}

resource "aws_ecs_service" "backend" {
  name            = "backend"
  cluster         = aws_ecs_cluster.main.id
  task_definition = aws_ecs_task_definition.backend.arn
  desired_count   = 2 # rolling deploys with no downtime; survives one task dying
  launch_type     = "FARGATE"

  network_configuration {
    subnets         = module.vpc.private_subnets
    security_groups = [aws_security_group.tasks.id]
  }
  load_balancer {
    target_group_arn = aws_lb_target_group.backend.arn
    container_name   = "backend"
    container_port   = 8000
  }
  deployment_circuit_breaker { # a deploy whose tasks keep failing health checks rolls itself back
    enable   = true
    rollback = true
  }
  health_check_grace_period_seconds = 240
  lifecycle { ignore_changes = [task_definition] }
}

# ---- web: Caddy serving the Angular bundle ----
resource "aws_ecs_task_definition" "web" {
  family                   = "erp-ask-web"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 256
  memory                   = 512
  execution_role_arn       = aws_iam_role.task_execution.arn

  container_definitions = jsonencode([{
    name         = "web"
    image        = "${aws_ecr_repository.repo["web"].repository_url}:bootstrap"
    essential    = true
    portMappings = [{ containerPort = 80 }]
    logConfiguration = {
      logDriver = "awslogs"
      options   = { awslogs-group = "/erp-ask/web", awslogs-region = var.region, awslogs-stream-prefix = "ecs" }
    }
  }])
  lifecycle { ignore_changes = [container_definitions] }
}

resource "aws_ecs_service" "web" {
  name            = "web"
  cluster         = aws_ecs_cluster.main.id
  task_definition = aws_ecs_task_definition.web.arn
  desired_count   = 2
  launch_type     = "FARGATE"
  network_configuration {
    subnets         = module.vpc.private_subnets
    security_groups = [aws_security_group.tasks.id]
  }
  load_balancer {
    target_group_arn = aws_lb_target_group.web.arn
    container_name   = "web"
    container_port   = 80
  }
  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }
  lifecycle { ignore_changes = [task_definition] }
}

# ---- odoo-init: a ONE-OFF task, not a service ----
# Installs the Odoo demo modules into the `odoo` database on RDS and applies the read-only role.
# The backend only ever reads that database, so the Odoo web server itself is not deployed.
# Run it once:  aws ecs run-task --cluster erp-ask --task-definition erp-ask-odoo-init ...
resource "aws_ecs_task_definition" "odoo_init" {
  family                   = "erp-ask-odoo-init"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 2048
  memory                   = 4096
  execution_role_arn       = aws_iam_role.task_execution.arn

  container_definitions = jsonencode([{
    name       = "odoo-init"
    image      = "odoo:20.0-20261203"
    essential  = true
    entryPoint = ["sh", "-c", "mkdir -p /init && echo \"$INIT_SH\" > /init/init.sh && echo \"$READER_SQL\" > /init/erp_reader.sql && sh /init/init.sh"]
    environment = [
      { name = "ERP_DB_HOST", value = aws_db_instance.main.address },
      { name = "ERP_DB_NAME", value = "odoo" },
      { name = "ERP_DB_ADMIN_USER", value = "erp_admin" },
      { name = "ERP_DB_READONLY_USER", value = "erp_reader" },
      { name = "INIT_SH", value = file("${path.module}/../odoo/init.sh") },
      { name = "READER_SQL", value = file("${path.module}/../sql/erp_reader.sql") },
    ]
    secrets = [for s in local.secrets : s if contains(["ERP_DB_ADMIN_PASSWORD", "ERP_DB_READONLY_PASSWORD"], s.name)]
    logConfiguration = {
      logDriver = "awslogs"
      options   = { awslogs-group = "/erp-ask/odoo-init", awslogs-region = var.region, awslogs-stream-prefix = "ecs" }
    }
  }])
}

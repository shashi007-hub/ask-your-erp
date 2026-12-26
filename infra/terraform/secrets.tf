# Everything sensitive lives in one Secrets Manager secret. ECS injects each key into the container
# as an environment variable at start; the values are never in the task definition, git, or logs.
resource "random_password" "session" {
  length  = 48
  special = false
}

resource "aws_secretsmanager_secret" "app" {
  name = "erp-ask/app"
}

resource "aws_secretsmanager_secret_version" "app" {
  secret_id = aws_secretsmanager_secret.app.id
  secret_string = jsonencode({
    ERP_DB_ADMIN_PASSWORD    = random_password.db_admin.result
    ERP_DB_READONLY_PASSWORD = random_password.erp_reader.result
    APP_DATABASE_URL         = "postgresql+psycopg://erp_admin:${random_password.db_admin.result}@${aws_db_instance.main.address}:5432/app"
    SESSION_SECRET           = random_password.session.result
    SARVAM_API_KEY           = "SET_ME_IN_THE_CONSOLE" # replaced by hand; see ignore_changes below
    DEMO_PASSWORD            = "SET_ME_IN_THE_CONSOLE"
  })
  # Terraform writes the generated values once; you overwrite the two placeholders by hand
  # and Terraform will not put the placeholders back.
  lifecycle { ignore_changes = [secret_string] }
}

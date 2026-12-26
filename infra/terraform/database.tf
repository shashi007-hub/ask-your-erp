# One managed Postgres 17 instance holding two databases: `odoo` (the ERP data we query)
# and `app` (users, questions, llm_calls, pgvector embeddings). They stay separate by database and role.
resource "random_password" "db_admin" {
  length  = 32
  special = false
}

resource "random_password" "erp_reader" {
  length  = 32
  special = false
}

resource "aws_db_subnet_group" "main" {
  name       = "erp-ask"
  subnet_ids = module.vpc.database_subnets
}

resource "aws_db_parameter_group" "pg17" {
  name   = "erp-ask-pg17"
  family = "postgres17"
  # pgvector is available on RDS; `CREATE EXTENSION vector` runs in the first Alembic migration.
}

resource "aws_db_instance" "main" {
  identifier             = "erp-ask"
  engine                 = "postgres"
  engine_version         = "17"
  instance_class         = var.db_instance_class
  allocated_storage      = 50
  max_allocated_storage  = 200 # grows by itself
  storage_encrypted      = true
  db_name                = "app"
  username               = "erp_admin"
  password               = random_password.db_admin.result
  db_subnet_group_name   = aws_db_subnet_group.main.name
  vpc_security_group_ids = [aws_security_group.db.id]
  parameter_group_name   = aws_db_parameter_group.pg17.name

  multi_az                  = false # true for real HA (doubles the DB cost)
  backup_retention_period   = 7     # daily automated backups, point-in-time restore
  deletion_protection       = true
  skip_final_snapshot       = false
  final_snapshot_identifier = "erp-ask-final"
}

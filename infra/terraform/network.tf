# Two availability zones: the load balancer and RDS both require it.
data "aws_availability_zones" "az" { state = "available" }

module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "~> 6.0"

  name = "erp-ask"
  cidr = "10.20.0.0/16"
  azs  = slice(data.aws_availability_zones.az.names, 0, 2)

  public_subnets   = ["10.20.0.0/24", "10.20.1.0/24"]   # load balancer
  private_subnets  = ["10.20.10.0/24", "10.20.11.0/24"] # containers
  database_subnets = ["10.20.20.0/24", "10.20.21.0/24"] # RDS: no route to the internet at all

  enable_nat_gateway = true # containers reach the LLM API and ECR through it
  single_nat_gateway = true # one is enough for a demo; one per AZ for real HA
}

# Who may talk to whom. Each layer only accepts traffic from the layer in front of it.
resource "aws_security_group" "alb" {
  name_prefix = "erp-ask-alb-"
  vpc_id      = module.vpc.vpc_id
  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  ingress { # only to redirect to HTTPS
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = [module.vpc.vpc_cidr_block]
  }
}

resource "aws_security_group" "tasks" {
  name_prefix = "erp-ask-tasks-"
  vpc_id      = module.vpc.vpc_id
  ingress { # backend :8000 and web :80, only from the load balancer
    from_port       = 80
    to_port         = 8000
    protocol        = "tcp"
    security_groups = [aws_security_group.alb.id]
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_security_group" "db" {
  name_prefix = "erp-ask-db-"
  vpc_id      = module.vpc.vpc_id
  ingress { # Postgres, only from the containers
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [aws_security_group.tasks.id]
  }
}

output "url" {
  value = "https://${var.domain}"
}

output "deploy_role_arn" {
  value       = aws_iam_role.deploy.arn
  description = "Set as the AWS_DEPLOY_ROLE_ARN variable in GitHub."
}

output "ecr_registry" {
  value       = split("/", aws_ecr_repository.repo["backend"].repository_url)[0]
  description = "Set as the ECR_REGISTRY variable in GitHub."
}

output "odoo_init_command" {
  description = "Run once after the first apply to load the Odoo demo data into RDS."
  value       = "aws ecs run-task --cluster erp-ask --launch-type FARGATE --task-definition erp-ask-odoo-init --network-configuration 'awsvpcConfiguration={subnets=[${join(",", module.vpc.private_subnets)}],securityGroups=[${aws_security_group.tasks.id}]}'"
}

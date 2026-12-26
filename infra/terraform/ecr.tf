# Private image registry. CI pushes here; ECS pulls from here over the AWS network.
locals {
  repos = toset(["backend", "web"])
}

resource "aws_ecr_repository" "repo" {
  for_each             = local.repos
  name                 = "erp-ask/${each.key}"
  image_tag_mutability = "IMMUTABLE" # a tag (git SHA) always means the same bytes
  image_scanning_configuration { scan_on_push = true }
}

resource "aws_ecr_lifecycle_policy" "keep_recent" {
  for_each   = local.repos
  repository = aws_ecr_repository.repo[each.key].name
  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "keep the last 20 images"
      selection    = { tagStatus = "any", countType = "imageCountMoreThan", countNumber = 20 }
      action       = { type = "expire" }
    }]
  })
}

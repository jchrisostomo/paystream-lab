# configurações do próprio Terraform (versão exigida, providers)

terraform {
  required_version = ">= 1.17" # qualquer versão maior ou igual a 1.17.x (exemplo: aceita 1.18)

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0" # qualquer versão da "familia" 6.x (ex: não aceita 7.0)
    }
  }
}
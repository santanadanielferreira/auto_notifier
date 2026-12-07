#!/usr/bin/env bash
set -euo pipefail

# Script de preparacao para EC2 Ubuntu/Debian Free Tier (t3.micro - 1 GB RAM)

echo "1. Configurando arquivo Swap de 2 GB para evitar OOM em t3.micro..."
if [ ! -f /swapfile ]; then
  sudo fallocate -l 2G /swapfile
  sudo chmod 600 /swapfile
  sudo mkswap /swapfile
  sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
  echo "Swap criado e ativado."
else
  echo "Swap ja existe."
fi

echo "2. Instalando Docker e Docker Compose plugin..."
sudo apt-get update -y
sudo apt-get install -y ca-certificates curl gnupg
if ! command -v docker >/dev/null 2>&1; then
  curl -fsSL https://get.docker.com | sudo sh
  sudo usermod -aG docker "$USER"
fi

echo ""
echo "=== CHECKLIST DE SEGURANCA E CUSTO ZERO (AWS FREE TIER) ==="
echo "- Use apenas 1 instancia EC2 t3.micro (750h/mes gratis nos primeiros 12 meses)."
echo "- Mantenha o Security Group restrito: porta 22 apenas para seu IP; porta 80/443 para acesso ao painel."
echo "- Nao crie RDS com Public Access = Yes (IPv4 publico extra gera cobranca mensal)."
echo "- Crie um AWS Budget de US$ 1.00 com alerta por e-mail antes de subir em producao."
echo "- Suba a stack com: cp .env.example .env && docker compose --profile whatsapp up -d --build"

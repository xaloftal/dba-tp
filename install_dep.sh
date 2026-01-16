#!/bin/bash

# Este script instala as dependências necessárias para executar o script analise_query.py:
# 1. Python 3
# 2. PostgreSQL Client (para o comando 'psql')

echo_success() {
    echo "✅ $1"
}

echo_error() {
    echo "❌ Erro: $1"
    exit 1
}

OS="$(uname -s)"

case "${OS}" in
    Linux*)
        echo "Sistema Operativo detetado: Linux"
        # Verifica se o gestor de pacotes é APT (comum em Debian, Ubuntu, etc.)
        if [ -x "$(command -v apt-get)" ]; then
            echo "A usar o gestor de pacotes APT..."
            
            # Atualizar a lista de pacotes
            echo "A atualizar a lista de pacotes (pode pedir a sua password)..."
            sudo apt-get update
            
            # Instalar Python 3 e o cliente PostgreSQL
            echo "A instalar python3 e postgresql-client..."
            sudo apt-get install -y python3 python3-pip postgresql-client
            
            echo_success "Dependências para Linux (Debian/Ubuntu) instaladas com sucesso!"

        
        else
            echo_error "Gestor de pacotes APT não encontrado. Por favor, instale 'python3' e 'postgresql-client' manualmente usando o gestor de pacotes da sua distribuição (ex: dnf, yum, pacman)."
        fi
        ;;
    Darwin*)
        echo "Sistema Operativo detetado: macOS"
        # Verifica se o Homebrew está instalado
        if ! [ -x "$(command -v brew)" ]; then
            echo_error "Homebrew (brew) não encontrado. Por favor, instale o Homebrew primeiro visitando https://brew.sh"
        fi
        
        echo "A usar o gestor de pacotes Homebrew..."
        
        # Atualizar o Homebrew
        echo "A atualizar o Homebrew..."
        brew update
        
        # Instalar Python 3 e o cliente PostgreSQL
        echo "A instalar python e postgresql..."
        brew install python postgresql
        
        echo_success "Dependências para macOS instaladas com sucesso!"
        ;;
    *)
        echo_error "Sistema Operativo não suportado por este script: ${OS}. Por favor, instale 'Python 3' e 'PostgreSQL Client' manualmente."
        ;;
esac

echo ""
echo "Instalação concluída. Agora pode executar o script Python."

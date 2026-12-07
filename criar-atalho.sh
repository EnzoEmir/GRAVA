#!/usr/bin/env bash
# Cria o atalho do GRAVA no menu de aplicativos e na área de trabalho (Linux).
# Se a pasta do projeto mudar de lugar, rode de novo: o atalho é substituído.
set -euo pipefail
cd "$(dirname "$0")"
pasta_projeto="$(pwd)"

pasta_aplicativos="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$pasta_aplicativos"
atalho_menu="$pasta_aplicativos/grava.desktop"

cat > "$atalho_menu" <<FIM
[Desktop Entry]
Type=Application
Name=GRAVA
Comment=Gera Resumos, Avalia e Verifica o Aprendizado
Exec=bash "$pasta_projeto/iniciar.sh"
Path=$pasta_projeto
Icon=$pasta_projeto/app/estatico/imagens/grava.png
Terminal=true
Categories=Education;
FIM
chmod +x "$atalho_menu"
echo "Atalho criado no menu de aplicativos: $atalho_menu"

area_de_trabalho="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
if [ -d "$area_de_trabalho" ] && [ "$area_de_trabalho" != "$HOME" ]; then
    cp "$atalho_menu" "$area_de_trabalho/grava.desktop"
    chmod +x "$area_de_trabalho/grava.desktop"
    # No GNOME, um atalho na área de trabalho só abre depois de marcado como confiável.
    gio set "$area_de_trabalho/grava.desktop" metadata::trusted true 2>/dev/null || true
    echo "Atalho criado na área de trabalho: $area_de_trabalho/grava.desktop"
fi

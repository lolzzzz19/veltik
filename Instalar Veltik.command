#!/bin/bash
# Copia Veltik a ~/Applications (sin pedir contraseña) y crea el acceso directo en el Escritorio.
D="$(cd "$(dirname "$0")" && pwd)"
ORIGEN="$D/Veltik.app"
DESTINO="$HOME/Applications/Veltik.app"
[ -d "$ORIGEN" ] || { echo "No encuentro Veltik.app junto a este archivo."; read -n1 -p "Enter para cerrar"; exit 1; }
mkdir -p "$HOME/Applications"
rm -rf "$DESTINO"
cp -R "$ORIGEN" "$DESTINO"
xattr -cr "$DESTINO" 2>/dev/null
rm -f "$HOME/Desktop/Veltik"
osascript -e 'tell application "Finder"' \
  -e "make new alias file at (path to desktop folder) to (POSIX file \"$DESTINO\" as alias) with properties {name:\"Veltik\"}" \
  -e 'end tell' >/dev/null 2>&1 || ln -sf "$DESTINO" "$HOME/Desktop/Veltik"
echo "Listo: Veltik está en ~/Applications y hay un acceso directo en el Escritorio."
open "$DESTINO"

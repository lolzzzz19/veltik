#!/bin/bash
# Crea Veltik.dmg en una Mac Intel. Instala Python y las librerías que falten.
cd "$(dirname "$0")" || exit 1
xattr -cr . 2>/dev/null; chmod +x *.command 2>/dev/null
VERSION="1.5.0"
BASE="$HOME/.veltik-build"
ENV="$BASE/venv"

fallo() { echo; echo "Algo falló: $1"; echo "Mandá una captura de las últimas líneas."; if [ -z "$CI" ]; then read -n1 -p "Enter para cerrar"; fi; exit 1; }

[ "$(uname)" = "Darwin" ] || fallo "esto se ejecuta en una Mac."
[ "$(uname -m)" = "x86_64" ] || fallo "este script es para Mac con procesador Intel."

# --- 1. Qué versión de Qt usar según el macOS de esta Mac ---
OSV="$(sw_vers -productVersion)"
MAYOR="${OSV%%.*}"; RESTO="${OSV#*.}"; MENOR="${RESTO%%.*}"
if [ -n "$QT" ]; then :
elif [ "$MAYOR" -ge 11 ]; then QT=6
elif [ "$MAYOR" -eq 10 ] && [ "$MENOR" -ge 13 ]; then QT=2
else fallo "macOS $OSV es demasiado viejo (se necesita 10.13 o más)."; fi
if [ "$QT" = "2" ]; then
  PAQUETE="PySide2==5.15.2.1"; MINIMO="10.13"; ETIQUETA="antiguo"
else
  PAQUETE="PySide6==6.5.3"; MINIMO="11.0"; ETIQUETA="moderno"
fi
echo "macOS $OSV -> motor Qt$QT (corre en macOS $MINIMO o más)"

# --- 2. Python 3.10 ---
PY=""
for p in /Library/Frameworks/Python.framework/Versions/3.10/bin/python3.10 "$(command -v python3.10)"; do
  [ -x "$p" ] && PY="$p" && break
done
if [ -z "$PY" ]; then
  echo "Instalando Python 3.10 (te va a pedir la contraseña de la Mac)..."
  curl -L -f -o /tmp/python310.pkg https://www.python.org/ftp/python/3.10.11/python-3.10.11-macos11.pkg || fallo "no pude bajar Python."
  sudo installer -pkg /tmp/python310.pkg -target / || fallo "no se pudo instalar Python."
  PY=/Library/Frameworks/Python.framework/Versions/3.10/bin/python3.10
fi

# --- 3. Entorno con las librerías ---
rm -rf "$ENV"; mkdir -p "$BASE"
"$PY" -m venv "$ENV" || fallo "no pude crear el entorno."
"$ENV/bin/python" -m pip install --upgrade pip || fallo "pip."
"$ENV/bin/python" -m pip install --no-cache-dir "$PAQUETE" pyinstaller || fallo "no pude instalar $PAQUETE."

# --- 4. Compilar la app ---
rm -rf build dist
"$ENV/bin/pyinstaller" --noconfirm --clean --windowed --name Veltik \
  --icon icono.icns --osx-bundle-identifier org.veltik.navegador \
  --add-data "icono.png:." --exclude-module tkinter veltik.py || fallo "falló la compilación."

APP="dist/Veltik.app"
PL="$APP/Contents/Info.plist"
pset() { /usr/libexec/PlistBuddy -c "Set :$1 $2" "$PL" 2>/dev/null || /usr/libexec/PlistBuddy -c "Add :$1 string $2" "$PL"; }
pset CFBundleShortVersionString "$VERSION"
pset CFBundleVersion "$VERSION"
pset LSMinimumSystemVersion "$MINIMO"
pset NSCameraUsageDescription "Las páginas web pueden pedir acceso a la cámara."
pset NSMicrophoneUsageDescription "Las páginas web pueden pedir acceso al micrófono."
/usr/libexec/PlistBuddy -c "Set :NSHighResolutionCapable true" "$PL" 2>/dev/null || /usr/libexec/PlistBuddy -c "Add :NSHighResolutionCapable bool true" "$PL"
xattr -cr "$APP"
codesign --force --deep --sign - "$APP" 2>/dev/null || echo "(aviso: no se pudo firmar, no es grave)"

# --- 5. Armar el .dmg ---
SALIDA="dist/Veltik-$VERSION-mac-$ETIQUETA.dmg"
STAGE="$(mktemp -d)/Veltik"; mkdir -p "$STAGE"
cp -R "$APP" "$STAGE/"
ln -s /Applications "$STAGE/Applications"
cp "Instalar Veltik.command" "$STAGE/"; chmod +x "$STAGE/Instalar Veltik.command"
rm -f "$SALIDA"
hdiutil create -volname "Veltik" -srcfolder "$STAGE" -ov -format UDZO "$SALIDA" || fallo "no pude crear el .dmg."

# --- 6. Instalar acá mismo + acceso directo (SIN_INSTALAR=1 para saltearlo) ---
if [ -z "$SIN_INSTALAR" ]; then bash "$STAGE/Instalar Veltik.command"; fi

echo; echo "Listo: $SALIDA"
if [ -z "$CI" ]; then
  open dist
  read -n1 -p "Enter para cerrar"
fi
exit 0

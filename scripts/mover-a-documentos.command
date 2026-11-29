#!/bin/bash
# Mueve el sitio fuera de iCloud a Documentos de esta Mac y recompila la app.
set -euo pipefail

SRC="/Users/josue/Library/Mobile Documents/com~apple~CloudDocs/Documents/iglesia-gethsemani.github.io"
DST="/Users/josue/Documents/iglesia-gethsemani.github.io"

echo "Copiando el sitio a Documentos. Esto baja los archivos que iCloud tenga en la nube."
mkdir -p "$DST"
rsync -a "$SRC/" "$DST/"

cd "$DST"
APP="dist/Publicar semana.app"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
swiftc -O -framework Cocoa -framework UniformTypeIdentifiers \
  -o "$APP/Contents/MacOS/Publicar semana" \
  scripts/macapp/main.swift
cp scripts/macapp/AppIcon.icns "$APP/Contents/Resources/AppIcon.icns"
cat > "$APP/Contents/Info.plist" << 'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleExecutable</key><string>Publicar semana</string>
  <key>CFBundleIdentifier</key><string>com.iglesia-gethsemani.publicar-semana</string>
  <key>CFBundleName</key><string>Publicar semana</string>
  <key>CFBundleDisplayName</key><string>Publicar semana</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleIconFile</key><string>AppIcon</string>
  <key>CFBundleShortVersionString</key><string>1.2</string>
  <key>CFBundleVersion</key><string>3</string>
  <key>LSMinimumSystemVersion</key><string>13.0</string>
  <key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
EOF
STAGE="$(mktemp -d /tmp/publicar-semana.XXXXXX)"
ditto --norsrc "$APP" "$STAGE/Publicar semana.app"
xattr -cr "$STAGE/Publicar semana.app"
codesign --force --deep --sign - "$STAGE/Publicar semana.app"
rm -rf "$APP"
ditto --norsrc "$STAGE/Publicar semana.app" "$APP"

echo
echo "Listo: $DST"
echo "La app quedó en: $DST/dist/Publicar semana.app"
echo "Puedes copiar esa app al Escritorio. El sitio ya no debe usarse desde iCloud."
echo "Cuando cierres Cursor en la carpeta vieja, bórrala de iCloud Drive."

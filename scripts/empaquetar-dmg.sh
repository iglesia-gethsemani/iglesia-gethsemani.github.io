#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."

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
  <key>CFBundleExecutable</key>
  <string>Publicar semana</string>
  <key>CFBundleIdentifier</key>
  <string>com.iglesia-gethsemani.publicar-semana</string>
  <key>CFBundleName</key>
  <string>Publicar semana</string>
  <key>CFBundleDisplayName</key>
  <string>Publicar semana</string>
  <key>CFBundlePackageType</key>
  <string>APPL</string>
  <key>CFBundleShortVersionString</key>
  <string>1.1</string>
  <key>CFBundleVersion</key>
  <string>2</string>
  <key>CFBundleIconFile</key>
  <string>AppIcon</string>
  <key>LSMinimumSystemVersion</key>
  <string>13.0</string>
  <key>NSHighResolutionCapable</key>
  <true/>
</dict>
</plist>
EOF

STAGE="$(mktemp -d /tmp/publicar-semana.XXXXXX)"
ditto --norsrc "$APP" "$STAGE/Publicar semana.app"
xattr -cr "$STAGE/Publicar semana.app"
codesign --force --deep --sign - "$STAGE/Publicar semana.app"
rm -rf "$APP"
ditto --norsrc "$STAGE/Publicar semana.app" "$APP"

mkdir -p "$STAGE/dmg"
cp -R "$STAGE/Publicar semana.app" "$STAGE/dmg/"
ln -s /Applications "$STAGE/dmg/Applications"
hdiutil create \
  -volname "Publicar semana" \
  -srcfolder "$STAGE/dmg" \
  -ov \
  -format UDZO \
  "$HOME/Desktop/Publicar semana.dmg"

echo "Listo: $HOME/Desktop/Publicar semana.dmg"

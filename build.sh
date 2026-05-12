#!/usr/bin/env bash
# Build script for BatchCrop Pro
# Generates: standalone venv runner, .deb package, AppImage

set -euo pipefail
APP=batchcrop-pro
VERSION=1.0.0
BUILD_DIR="$(pwd)/dist"

echo "=== BatchCrop Pro Build Script ==="
echo "Version: $VERSION"
echo ""

# ── 1. Check dependencies ──────────────────────────────────────────────────
check_cmd() {
    if ! command -v "$1" &>/dev/null; then
        echo "ERROR: '$1' not found. Install it and retry."
        exit 1
    fi
}

check_cmd python3
check_cmd pip3

mkdir -p "$BUILD_DIR"

# ── 2. Create virtual environment & install ────────────────────────────────
echo "[1/4] Creating virtual environment..."
python3 -m venv "$BUILD_DIR/venv"
"$BUILD_DIR/venv/bin/pip" install --upgrade pip wheel -q
"$BUILD_DIR/venv/bin/pip" install -r requirements.txt -q
"$BUILD_DIR/venv/bin/pip" install . -q
echo "      Done."

# ── 3. Create launcher script ──────────────────────────────────────────────
echo "[2/4] Creating launcher script..."
cat > "$BUILD_DIR/$APP" <<EOF
#!/usr/bin/env bash
SCRIPT_DIR="\$(cd "\$(dirname "\${BASH_SOURCE[0]}")" && pwd)"
exec "\$SCRIPT_DIR/venv/bin/python" "\$SCRIPT_DIR/../main.py" "\$@"
EOF
chmod +x "$BUILD_DIR/$APP"

# CLI launcher
cat > "$BUILD_DIR/$APP-cli" <<EOF
#!/usr/bin/env bash
SCRIPT_DIR="\$(cd "\$(dirname "\${BASH_SOURCE[0]}")" && pwd)"
exec "\$SCRIPT_DIR/venv/bin/python" "\$SCRIPT_DIR/../cli.py" "\$@"
EOF
chmod +x "$BUILD_DIR/$APP-cli"
echo "      Done."

# ── 4. .deb package (optional) ─────────────────────────────────────────────
if command -v dpkg-deb &>/dev/null; then
    echo "[3/4] Building .deb package..."
    DEB_DIR="$BUILD_DIR/deb_root"
    INSTALL_PREFIX="$DEB_DIR/opt/$APP"
    mkdir -p "$INSTALL_PREFIX" \
             "$DEB_DIR/usr/share/applications" \
             "$DEB_DIR/usr/local/bin" \
             "$DEB_DIR/DEBIAN"

    # Copy source
    cp -r batchcrop_pro main.py cli.py requirements.txt "$INSTALL_PREFIX/"

    # Install Python deps into package
    python3 -m venv "$INSTALL_PREFIX/venv"
    "$INSTALL_PREFIX/venv/bin/pip" install -r requirements.txt -q

    # Launcher
    cat > "$DEB_DIR/usr/local/bin/$APP" <<EOF2
#!/usr/bin/env bash
exec /opt/$APP/venv/bin/python /opt/$APP/main.py "\$@"
EOF2
    chmod +x "$DEB_DIR/usr/local/bin/$APP"

    cat > "$DEB_DIR/usr/local/bin/$APP-cli" <<EOF2
#!/usr/bin/env bash
exec /opt/$APP/venv/bin/python /opt/$APP/cli.py "\$@"
EOF2
    chmod +x "$DEB_DIR/usr/local/bin/$APP-cli"

    # Desktop entry
    cp "packaging/$APP.desktop" "$DEB_DIR/usr/share/applications/"

    # Control file
    INSTALLED_SIZE=$(du -sk "$INSTALL_PREFIX" | cut -f1)
    cat > "$DEB_DIR/DEBIAN/control" <<EOF2
Package: $APP
Version: $VERSION
Section: graphics
Priority: optional
Architecture: amd64
Installed-Size: $INSTALLED_SIZE
Depends: python3 (>= 3.11), python3-pyqt6 | python3-qt6
Maintainer: BatchCrop Pro <noreply@batchcrop.pro>
Description: Professional batch image cropping for Linux
 BatchCrop Pro is a modern dark-mode application for batch-cropping
 images with multiple crop modes, parallel processing, EXIF preservation,
 and a full CLI interface.
EOF2

    dpkg-deb --build "$DEB_DIR" "$BUILD_DIR/${APP}_${VERSION}_amd64.deb"
    echo "      .deb: $BUILD_DIR/${APP}_${VERSION}_amd64.deb"
else
    echo "[3/4] dpkg-deb not found — skipping .deb build"
fi

# ── 5. AppImage (optional) ─────────────────────────────────────────────────
if command -v appimagetool &>/dev/null; then
    echo "[4/4] Building AppImage..."
    APPDIR="$BUILD_DIR/AppDir"
    mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/share/applications"

    cp -r batchcrop_pro main.py cli.py requirements.txt "$APPDIR/usr/bin/"
    cp "packaging/$APP.desktop" "$APPDIR/$APP.desktop"
    cp "packaging/$APP.desktop" "$APPDIR/usr/share/applications/"

    # AppRun
    cat > "$APPDIR/AppRun" <<'EOF2'
#!/usr/bin/env bash
APPDIR="$(dirname "$(readlink -f "$0")")"
export PYTHONPATH="$APPDIR/usr/bin:$PYTHONPATH"
exec python3 "$APPDIR/usr/bin/main.py" "$@"
EOF2
    chmod +x "$APPDIR/AppRun"

    appimagetool "$APPDIR" "$BUILD_DIR/${APP}-${VERSION}-x86_64.AppImage"
    echo "      AppImage: $BUILD_DIR/${APP}-${VERSION}-x86_64.AppImage"
else
    echo "[4/4] appimagetool not found — skipping AppImage build"
    echo "      Download from: https://github.com/AppImage/AppImageKit/releases"
fi

echo ""
echo "=== Build complete ==="
echo "Launcher: $BUILD_DIR/$APP"
echo "Run now:  $BUILD_DIR/$APP"

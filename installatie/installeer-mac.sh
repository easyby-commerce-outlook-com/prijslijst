#!/bin/bash
# Installeert of werkt Prijscheck bij op een Mac.
# Gebruik (in Terminal, één regel):
#   curl -fsSL https://github.com/easyby-commerce-outlook-com/prijslijst/releases/latest/download/installeer-mac.sh | bash
#
# KEUZE: installeren via Terminal i.p.v. de app in de browser downloaden.
# Een app die via de browser binnenkomt krijgt een 'quarantaine'-label en wordt
# door macOS geblokkeerd zolang hij niet bij Apple is aangemeld (notarisatie,
# Apple-ontwikkelaarsaccount €99/jaar). Via curl krijgt hij dat label niet.
set -euo pipefail
URL="https://github.com/easyby-commerce-outlook-com/prijslijst/releases/latest/download/Prijscheck-mac.zip"

if [ "$(uname -m)" != "arm64" ]; then
  echo "Deze Mac heeft geen Apple-chip (M1 of nieuwer). Prijscheck werkt hier helaas niet."
  exit 1
fi

DOEL="/Applications"
[ -w "$DOEL" ] || { DOEL="$HOME/Applications"; mkdir -p "$DOEL"; }

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
echo "Prijscheck downloaden…"
curl -fL --progress-bar -o "$TMP/p.zip" "$URL"
ditto -x -k "$TMP/p.zip" "$TMP"
[ -d "$TMP/Prijscheck.app" ] || { echo "Download onvolledig. Probeer het opnieuw."; exit 1; }

pkill -f "Prijscheck.app/Contents/MacOS/Prijscheck" 2>/dev/null || true
rm -rf "$DOEL/Prijscheck.app"
ditto "$TMP/Prijscheck.app" "$DOEL/Prijscheck.app"
xattr -cr "$DOEL/Prijscheck.app" 2>/dev/null || true

echo "Klaar: Prijscheck staat in $DOEL. Je gegevens staan in $HOME/Prijscheck."
open "$DOEL/Prijscheck.app"

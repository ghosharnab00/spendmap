#!/bin/zsh
# Optional: builds a double-clickable "Spend Map.app" next to this folder (macOS).
DIR="$(cd "$(dirname "$0")" && pwd)"
TMP="$(mktemp -d)/launcher.applescript"
cat > "$TMP" <<AS
on run
	do shell script "/bin/zsh " & quoted form of "$DIR/run.sh"
end run
AS
osacompile -o "$DIR/../Spend Map.app" "$TMP" && echo "Built: $(cd "$DIR/.." && pwd)/Spend Map.app"

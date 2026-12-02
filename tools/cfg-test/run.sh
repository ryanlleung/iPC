#!/bin/sh
# Builds and runs the host test of the settings store, the saved valve
# position and the trend slots (test_cfg.c). Needs gcc; uses the LVGL library
# that tools/ui-preview builds (for lv_snprintf and the tick). -v prints the
# link and event lines.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
PROJ="$HERE/../../firmware"
LVGL="$HERE/../ui-preview/out/liblvgl.a"
[ -f "$LVGL" ] || { echo "Build tools/ui-preview first (it compiles LVGL once)"; exit 1; }
mkdir -p "$HERE/out"
. "$HERE/../fw-inc.sh"
gcc -O1 -g -Wall -Wextra -Wno-unused-parameter -DIPC_LINK_ETHERNET=0 -DLV_CONF_INCLUDE_SIMPLE -DLV_LVGL_H_INCLUDE_SIMPLE \
  -I"$PROJ/lvgl_940" -I"$PROJ/lvgl_940/lv_conf/heavy" $FW_INC \
  -o "$HERE/out/test_cfg" "$HERE/test_cfg.c" \
  "$PROJ/app/cfg.c" "$PROJ/app/cal.c" "$PROJ/app/valvepos.c" "$PROJ/app/trendlog.c" \
  "$PROJ/lib/store/store.c" "$PROJ/lib/net/netaddr.c" "$PROJ/lib/trend/trend.c" "$PROJ/lib/board/fixed.c" "$LVGL" -lm
"$HERE/out/test_cfg" "$@"

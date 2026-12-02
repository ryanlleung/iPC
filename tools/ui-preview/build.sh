#!/bin/sh
# Builds the host screen render and writes one PNG per scenario to out/.
# Needs gcc and python3 with Pillow. LVGL is compiled once into out/liblvgl.a.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
PROJ="$HERE/../../firmware"
OUT="$HERE/out"
mkdir -p "$OUT/lvgl"
. "$HERE/../fw-inc.sh"
CFLAGS="-O1 -w -DIPC_LINK_ETHERNET=0 -DLV_CONF_INCLUDE_SIMPLE -DLV_LVGL_H_INCLUDE_SIMPLE \
  -I$PROJ/lvgl_940 -I$PROJ/lvgl_940/lv_conf/heavy \
  $FW_INC"

if [ ! -f "$OUT/liblvgl.a" ]; then
  echo "Compiling LVGL (once)..."
  find "$PROJ/lvgl_940/src" -name '*.c' | while read -r f; do
    o="$OUT/lvgl/$(echo "$f" | sed "s|$PROJ/lvgl_940/src/||; s|/|_|g").o"
    gcc $CFLAGS -c "$f" -o "$o"
  done
  ar rcs "$OUT/liblvgl.a" "$OUT"/lvgl/*.o
fi

# The screens (ui*.c) with the real settings store (cfg.c, cal.c) over a
# serial flash in RAM: Home states, Menu, keypad, dialogs and every page.
gcc $CFLAGS -DREAL_CAL -o "$OUT/preview" "$HERE/preview_main.c" "$HERE/fake_hw.c" \
  "$PROJ"/screens/ui.c "$PROJ"/screens/ui_home.c "$PROJ"/screens/ui_valve.c "$PROJ"/screens/ui_settings.c \
  "$PROJ"/screens/ui_trend.c "$PROJ"/screens/motor_screen.c "$PROJ"/screens/ui_img_logo.c \
  "$PROJ"/app/cfg.c "$PROJ"/app/cal.c "$PROJ"/app/trendlog.c \
  "$PROJ"/lib/uikit/*.c "$PROJ"/lib/trend/trend.c "$PROJ"/lib/store/store.c "$PROJ"/lib/net/netaddr.c \
  "$PROJ"/lib/board/fixed.c "$OUT/liblvgl.a" -lm
for s in splash notcal manual calib moving nodruck stop neg menu keypad confirm setpos \
         valve valvenc limithit calpage calpage2 calhelp calset handset bootpick faults detail diag help help3 back bootask bootmove \
         valve-travel valve-homing valve-limit valve-limiton \
         set-tune set-tunezone3 set-tunezones set-tuneauto set-tunehelp set-tunekp set-tunedraft set-saved set-tuneundo reset-ask reset-done \
         motor motor-settings motor-speed motor-held motor-moving \
         set-net set-remote set-netaddr set-netaddr2 set-netused \
         overon calsensor calvac trend trend1h trend1m notrend \
         auto autozone autostable autoreg autofirst autoask autosp automan autovalve paused homefail trendauto \
         shutask shutclose shutleave shutting off \
         dark-menu dark-manual dark-moving dark-keypad dark-confirm dark-auto dark-autoreg dark-paused dark-homefail \
         dark-trend dark-trendauto dark-faults dark-detail dark-diag dark-valve dark-set-tune \
         dark-motor dark-set-netaddr dark-help; do
  "$OUT/preview" "$s" "$OUT/$s.raw"
  python3 "$HERE/render.py" "$OUT/$s.raw" "$OUT/$s.png"
  rm "$OUT/$s.raw"
done
echo "Wrote the screen previews to $OUT"

#!/system/bin/sh
# 侧键真机验证脚本（只读：不改任何状态，只抓输入事件）
#
# 用法：
#   adb push scripts/verify_pen.sh /data/local/tmp/
#   adb shell sh /data/local/tmp/verify_pen.sh [抓取秒数，默认 20]
#
# 运行期间请用手写笔在屏幕上悬停/书写，并分别按一次上侧键、下侧键。
# 需要 root（KernelSU 的 adb shell 本身就是 root）。

DUR="${1:-20}"
OUT=/data/local/tmp/pen_capture_$$.txt

echo "== 1. 固件版本 =="
if [ -r /proc/nvt_fw_version ]; then
    cat /proc/nvt_fw_version
else
    echo "/proc/nvt_fw_version 不可读"
fi

echo
echo "== 2. 触控/笔输入节点 =="
PEN_EVENT=""
for ev in /dev/input/event*; do
    [ -e "$ev" ] || continue
    name=$(getevent -i "$ev" 2>/dev/null | sed -n 's/^ *name: *"\(.*\)"/\1/p' | head -1)
    case "$name" in
        *NVTCapacitivePen*|*Pen*) PEN_EVENT="$ev" ;;
    esac
done
if [ -z "$PEN_EVENT" ]; then
    # 退回到 getevent -pl 里含 BTN_STYLUS 的节点
    for ev in /dev/input/event*; do
        if getevent -pl "$ev" 2>/dev/null | grep -q BTN_STYLUS; then
            PEN_EVENT="$ev"
            break
        fi
    done
fi
if [ -z "$PEN_EVENT" ]; then
    echo "找不到笔输入节点，请确认笔处于连接/悬停状态（部分机型接笔后才会出现节点）"
    exit 1
fi
echo "笔节点: $PEN_EVENT"
getevent -pl "$PEN_EVENT" 2>/dev/null | grep -E 'BTN_STYLUS|BTN_TOOL_PEN|ABS_TILT|ABS_DISTANCE' | sed 's/^/  /'

echo
echo "== 3. 抓取 ${DUR}s（现在请按侧键）=="
timeout "$DUR" getevent -lt "$PEN_EVENT" > "$OUT" 2>&1
total=$(wc -l < "$OUT")
s1=$(grep -c 'BTN_STYLUS ' "$OUT" 2>/dev/null)
s2=$(grep -c 'BTN_STYLUS2' "$OUT" 2>/dev/null)
pu=$(grep -c 'KEY_PAGEUP' "$OUT" 2>/dev/null)
pd=$(grep -c 'KEY_PAGEDOWN' "$OUT" 2>/dev/null)

echo "总事件行: $total"
echo "BTN_STYLUS  行数: $s1"
echo "BTN_STYLUS2 行数: $s2"
echo "KEY_PAGEUP  行数: $pu   (kprobe 桥接方案才会出现)"
echo "KEY_PAGEDOWN行数: $pd   (kprobe 桥接方案才会出现)"
echo

if [ "${s1:-0}" -gt 0 ] || [ "${s2:-0}" -gt 0 ]; then
    echo "结果: 侧键已上报（固件路线生效）"
    echo "---- 事件摘录 ----"
    grep -E 'BTN_STYLUS' "$OUT" | head -20
elif [ "${pu:-0}" -gt 0 ] || [ "${pd:-0}" -gt 0 ]; then
    echo "结果: 侧键已上报（kprobe 桥接路线生效）"
    grep -E 'KEY_PAGE' "$OUT" | head -20
else
    echo "结果: 本次抓取里没有侧键事件"
    echo "  1) 确认操作时笔尖悬停在屏幕上方 5mm 内（笔在感应区里）"
    echo "  2) 确认按的是笔画侧面靠前端的那两个键"
    echo "  3) 若固件版本仍是 0x35 且补丁已刷入，说明笔上报格式化在主固件里，见 README 风险 2"
    echo "  4) 若完全没有笔事件，先确认笔本身在工作（ABS_X/ABS_Y 有变化）"
fi
echo
echo "原始抓取保留在 $OUT"

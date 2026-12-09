cd /mnt/c/CODING/codespace/xPsiphon/.idea/worktree-220
bad=0
for f in "$@"; do
  if [ -f "$f" ]; then
    n=$(tr -dc '\r' < "$f" | wc -c)
    if [ "$n" -gt 0 ]; then echo "CRLF: $f ($n)"; bad=1; fi
  fi
done
echo "crlf_scan_done bad=$bad"

cd /mnt/c/CODING/codespace/xPsiphon/.idea/worktree-220
for f in xpsiphon install.sh README.md README.fa.md configs/psiphon.US.config; do
  n=$(tr -dc "\r" < "$f" | wc -c)
  echo "$f CR=$n"
done

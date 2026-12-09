cd /mnt/c/CODING/codespace/xPsiphon/.idea/worktree-220
sed -i "s/\r$//" xpsiphon install.sh README.md README.fa.md CHANGELOG.md CHANGELOG.fa.md SECURITY.md tests/test_xpsiphon.py tests/run_all.sh docs/*.md tools/*.py configs/*.config LICENSE .gitignore
for f in xpsiphon install.sh README.md; do
  echo "$f CR=$(tr -dc "\r" < "$f" | wc -c)"
done

cd /mnt/c/CODING/codespace/xPsiphon/.idea/worktree-220
git --work-tree=. -c core.autocrlf=false checkout -- . 2>&1 | head -5
echo "HEAD:xpsiphon first bytes:"
git -c core.autocrlf=false show HEAD:xpsiphon | head -1 | od -c | head -2

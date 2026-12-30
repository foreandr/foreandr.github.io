#!/bin/bash
# Saves x-out to the x-posts branch.
cd x-out && test -n "$(ls)" || exit 0
rm -rf .git && git init -q -b x-posts
git config user.name 'github-actions[bot]'
git config user.email '41898282+github-actions[bot]@users.noreply.github.com'
git add -A && git commit -qm 'X posts'
for i in 1 2 3 4 5; do git -c http.extraheader="AUTHORIZATION: basic $(printf 'x-access-token:%s' "$TOKEN" | base64 -w0)" push -qf "https://github.com/$GITHUB_REPOSITORY" x-posts && exit 0; sleep 10; done; exit 1

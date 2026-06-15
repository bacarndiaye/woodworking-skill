#!/usr/bin/env bash
# =============================================================================
#  Publish the "Woodworking Skill" repository to YOUR GitHub account.
#
#  This script runs ON YOUR machine, with YOUR GitHub authentication.
#  It contains no credentials. It will:
#    1. replace the {{...}} tokens with your user / repo,
#    2. initialize the git repository and make the first commit,
#    3. create the PUBLIC repo and push the code (if the `gh` CLI is installed),
#    4. enable GitHub Pages on the /docs folder.
#
#  Usage:
#    ./setup-github.sh <github-user> <repo-name>
#  Example:
#    ./setup-github.sh jsmith woodworking-skill
# =============================================================================
set -euo pipefail

GH_USER="${1:-}"
REPO_NAME="${2:-}"
REPO_DESC="Claude skill: from a sketch to a complete build package — dimensioned plans, cut list, cutting diagram, and an interactive 3D model."

if [[ -z "$GH_USER" || -z "$REPO_NAME" ]]; then
  echo "Usage: ./setup-github.sh <github-user> <repo-name>"
  echo "Example: ./setup-github.sh jsmith woodworking-skill"
  exit 1
fi

REPO_URL="https://github.com/${GH_USER}/${REPO_NAME}"
PAGES_URL="https://${GH_USER}.github.io/${REPO_NAME}/"

echo "→ Repo   : ${REPO_URL}"
echo "→ Pages  : ${PAGES_URL}"
echo ""

# --- 1. Replace tokens in files -------------------------------------------
echo "1/4  Personalizing links…"
for f in README.md docs/index.html LICENSE; do
  sed -e "s#{{REPO_URL}}#${REPO_URL}#g" \
      -e "s#{{PAGES_URL}}#${PAGES_URL}#g" \
      -e "s#{{GH_USER}}#${GH_USER}#g" \
      -e "s#{{REPO_NAME}}#${REPO_NAME}#g" \
      "$f" > "$f.tmp" && mv "$f.tmp" "$f"
done
echo "     ✓ links updated"

# --- 2. Git init + commit -------------------------------------------------
echo "2/4  Initializing the git repository…"
if [[ ! -d .git ]]; then git init -q -b main; fi
git add -A
git commit -q -m "Woodworking skill: plans, cut list, cutting diagram, and interactive 3D model" || echo "     (nothing to commit)"
echo "     ✓ commit ready"

# --- 3. Create the PUBLIC repo + push -------------------------------------
echo "3/4  Creating the remote repository…"
if command -v gh >/dev/null 2>&1; then
  gh repo create "${GH_USER}/${REPO_NAME}" --public --source=. --remote=origin \
     --description "${REPO_DESC}" --push
  echo "     ✓ public repo created and code pushed"

  # --- 4. Enable GitHub Pages (/docs folder) ------------------------------
  echo "4/4  Enabling GitHub Pages…"
  gh api -X POST "repos/${GH_USER}/${REPO_NAME}/pages" \
     -f "source[branch]=main" -f "source[path]=/docs" 2>/dev/null \
     && echo "     ✓ Pages enabled" \
     || echo "     ⚠ Enable Pages manually: Settings → Pages → Branch: main / folder /docs"
  echo ""
  echo "🎉  Done."
  echo "    Repo    : ${REPO_URL}"
  echo "    Showcase: ${PAGES_URL}  (live in 1–2 min)"
else
  echo "     The GitHub CLI (gh) is not installed. Manual steps:"
  echo ""
  echo "     a) Create an empty PUBLIC repo named \"${REPO_NAME}\" at https://github.com/new"
  echo "        (no README, no .gitignore, no license)."
  echo "     b) Then run:"
  echo "           git remote add origin ${REPO_URL}.git"
  echo "           git push -u origin main"
  echo "     c) Enable the showcase: Settings → Pages → Source: Deploy from a branch"
  echo "        → Branch: main → folder: /docs → Save."
  echo ""
  echo "     The showcase will be live at: ${PAGES_URL}"
fi

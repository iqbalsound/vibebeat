#!/usr/bin/env bash
set -euo pipefail

# Publishes a newly built .deb package to the gh-pages APT repository and signs metadata.
# Usage: ./scripts/update_apt_repo.sh path/to/vibebeat_4.0.0_amd64.deb [GPG_KEY_ID]

DEB_FILE="${1:?Provide path to .deb file (e.g. dist/vibebeat_4.0.0_amd64.deb)}"
GPG_KEY="${2:-}"

if [ ! -f "$DEB_FILE" ]; then
  echo "ERROR: File not found: $DEB_FILE"
  exit 1
fi

DEB_ABS="$(realpath "$DEB_FILE")"
CURRENT_BRANCH="$(git rev-parse --abbrev-ref HEAD)"

git fetch origin gh-pages
git checkout gh-pages

EXISTING_DEB="$(find . -maxdepth 5 -name 'vibebeat*.deb' | head -n 1 || true)"
if [ -n "$EXISTING_DEB" ]; then
  TARGET_DIR="$(dirname "$EXISTING_DEB")"
else
  TARGET_DIR="pool/main/v/vibebeat"
fi

mkdir -p "$TARGET_DIR" dists/stable/main/binary-amd64
cp -f "$DEB_ABS" "$TARGET_DIR/"

apt-ftparchive packages "${TARGET_DIR%%/*}" > dists/stable/main/binary-amd64/Packages
gzip -kf dists/stable/main/binary-amd64/Packages

apt-ftparchive \
  -o APT::FTPArchive::Release::Origin="VibeBeat" \
  -o APT::FTPArchive::Release::Label="VibeBeat" \
  -o APT::FTPArchive::Release::Suite="stable" \
  -o APT::FTPArchive::Release::Codename="stable" \
  -o APT::FTPArchive::Release::Architectures="amd64" \
  -o APT::FTPArchive::Release::Components="main" \
  release dists/stable > dists/stable/Release

if [ -n "$GPG_KEY" ]; then
  gpg --default-key "$GPG_KEY" --yes --clearsign -o dists/stable/InRelease dists/stable/Release
  gpg --default-key "$GPG_KEY" --yes -abs -o dists/stable/Release.gpg dists/stable/Release
else
  gpg --yes --clearsign -o dists/stable/InRelease dists/stable/Release
  gpg --yes -abs -o dists/stable/Release.gpg dists/stable/Release
fi

git add .
git commit -m "chore(apt): publish $(basename "$DEB_ABS") to gh-pages APT repo"
git push origin gh-pages

git checkout "$CURRENT_BRANCH"
echo "Done! gh-pages APT repository updated with $(basename "$DEB_ABS")."

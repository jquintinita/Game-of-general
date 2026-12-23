#!/bin/sh
# build_all.sh RAW_DIR : builds the game version of every rank in every branch, four at a time.
cd "$(dirname "$0")" || exit 1
mkdir -p "$1"
for branch in army navy marines airforce; do
  for rank in general5 general4 general3 general2 general1 colonel ltcolonel major captain lt1 lt2 sergeant private spy flag; do
    echo "$rank $branch $1"
  done
done | xargs -P 4 -L 1 "${PYTHON:-python}" gog_game.py

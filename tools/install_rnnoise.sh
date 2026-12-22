#!/bin/sh
# Build the RNNoise LADSPA plugin (a neural-network noise remover for voice) and put it where
# Shareet looks for it. No sudo needed. Needs: git, gcc/g++, make, python3 with venv, internet.
# Source: https://github.com/werman/noise-suppression-for-voice (RNNoise is BSD, the plugin GPL-3).
set -e
target="$HOME/.local/share/shareet/ladspa"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

echo "Getting a private copy of cmake (pip, in a temporary folder)..."
python3 -m venv "$work/venv"
"$work/venv/bin/pip" install --quiet cmake

echo "Downloading the plugin source..."
git clone --quiet --depth 1 --recursive https://github.com/werman/noise-suppression-for-voice.git "$work/src"

echo "Building (a few minutes)..."
PATH="$work/venv/bin:$PATH" cmake -S "$work/src" -B "$work/build" -DCMAKE_BUILD_TYPE=Release \
    -DBUILD_LADSPA_PLUGIN=ON -DBUILD_VST_PLUGIN=OFF -DBUILD_VST3_PLUGIN=OFF -DBUILD_LV2_PLUGIN=OFF \
    -DBUILD_AU_PLUGIN=OFF -DBUILD_AUV3_PLUGIN=OFF -DBUILD_TESTS=OFF > /dev/null
PATH="$work/venv/bin:$PATH" cmake --build "$work/build" -j"$(nproc)" > /dev/null

mkdir -p "$target"
cp "$work/build/bin/ladspa/librnnoise_ladspa.so" "$target/"
echo "Installed $target/librnnoise_ladspa.so"

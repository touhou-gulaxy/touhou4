#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
output="${repo_root}/gfx/interface/icons/source/touhou_missing_texture_comp.dds"
work_dir="$(mktemp -d)"
trap 'rm -rf "${work_dir}"' EXIT

checker_draw=""
for y in $(seq 0 4 28); do
	for x in $(seq 0 4 28); do
		if (((x / 4 + y / 4) % 2)); then
			checker_draw+="rectangle ${x},${y} $((x + 3)),$((y + 3)) "
		fi
	done
done

magick \
	-size 32x32 "xc:#7515a2" \
	-fill "#120018" \
	-draw "${checker_draw}" \
	-filter point \
	-resize "44x44!" \
	"${work_dir}/checker.png"

magick \
	-size 56x56 xc:none \
	"${work_dir}/checker.png" \
	-gravity center \
	-composite \
	-define dds:compression=none \
	-define dds:mipmaps=0 \
	"${output}"

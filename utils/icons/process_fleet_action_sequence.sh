#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 2 || $# -gt 3 ]]; then
	echo "Usage: $0 <135x45-input.dds> <156x52-output.dds> [normal|rose]" >&2
	exit 2
fi

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
input="$1"
output="$2"
style="${3:-normal}"
work_dir="$(mktemp -d)"
trap 'rm -rf "${work_dir}"' EXIT

read -r source_width source_height < <(
	identify -format '%w %h\n' "${input}"
)
if [[ "${source_width}" != "135" || "${source_height}" != "45" ]]; then
	echo "Expected a 135x45 three-frame strip, got ${source_width}x${source_height}: ${input}" >&2
	exit 1
fi

lut_path="${work_dir}/rose_lut.png"
if [[ "${style}" == "rose" ]]; then
	magick \
		\( -size 1x96 gradient:"#240014-#7a1740" \) \
		\( -size 1x160 gradient:"#7a1740-#ffe0ef" \) \
		-append \
		"${lut_path}"
elif [[ "${style}" != "normal" ]]; then
	echo "Unknown style '${style}'; expected normal or rose." >&2
	exit 2
fi

frames=()
for frame in 0 1 2; do
	source_frame="${work_dir}/source_${frame}.png"
	upscaled_frame="${work_dir}/upscaled_${frame}.png"
	output_frame="${work_dir}/output_${frame}.png"

	magick "${input}" \
		-crop "45x45+$((frame * 45))+0" \
		+repage \
		"${source_frame}"

	"${repo_root}/utils/SCRNN_upscale/run.sh" \
		"${source_frame}" \
		"${upscaled_frame}" \
		--mode original \
		--scale 4 \
		--refine-strength 0.5

	if [[ "${style}" == "rose" ]]; then
		alpha_frame="${work_dir}/alpha_${frame}.png"
		rgb_frame="${work_dir}/rgb_${frame}.png"

		magick "${upscaled_frame}" \
			-alpha extract \
			-filter Lanczos \
			-resize "52x52!" \
			"${alpha_frame}"

		magick "${upscaled_frame}" \
			-alpha off \
			-colorspace gray \
			"${lut_path}" \
			-clut \
			-modulate 100,70,100 \
			-filter Lanczos \
			-resize "52x52!" \
			"${rgb_frame}"

		magick "${rgb_frame}" \
			"${alpha_frame}" \
			-alpha off \
			-compose CopyOpacity \
			-composite \
			"${output_frame}"
	else
		magick "${upscaled_frame}" \
			-filter Lanczos \
			-resize "52x52!" \
			"${output_frame}"
	fi

	frames+=("${output_frame}")
done

magick "${frames[@]}" \
	+append \
	-define dds:compression=none \
	-define dds:mipmaps=0 \
	"${output}"

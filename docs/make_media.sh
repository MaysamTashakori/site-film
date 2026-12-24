#!/bin/bash
# Pictures and films of the README, made from the sample film with the tool's own sound. Run after: python -m sitefilm all examples/zibato/film.json
set -e; cd "$(dirname "$0")"; O=../examples/zibato/out
ffmpeg -v error -y -ss 3.6 -t 13 -i $O/zibato-wide.mp4 -vf "fps=10,scale=680:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=64:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle" demo.gif
ffmpeg -v error -y -i $O/zibato-wide.mp4 -vf scale=1280:-2 -c:v libx264 -crf 25 -preset slow -c:a aac -b:a 128k -movflags +faststart zibato-wide.mp4
ffmpeg -v error -y -i $O/zibato-tall.mp4 -vf scale=720:-2 -c:v libx264 -crf 25 -preset slow -c:a aac -b:a 128k -movflags +faststart zibato-tall.mp4
cp ../examples/zibato/work/zibato-wide.png sheet.png
ls -la demo.gif *.mp4 sheet.png

#!/bin/bash
# Downloads the open datasets used by the project (re-runnable: resumes partial files).
set -u
cd "$(dirname "$0")/raw"
get() { curl -sL --retry 5 --retry-delay 5 -C - -o "$2" "$1" || echo "FAILED $2"; }
get https://ndownloader.figshare.com/files/33797774 connecticut/ct_images_and_labels.zip
get https://ndownloader.figshare.com/files/33806243 connecticut/tile_assignments.csv
get https://ndownloader.figshare.com/files/39255599 clark/labels.zip
get https://ndownloader.figshare.com/files/41489175 clark/README_Labels.txt
for f in polygonDataExceptVertices.csv:24115682 polygonVertices_PixelCoordinates.csv:24115688; do
  get https://ndownloader.figshare.com/files/${f#*:} bradbury/${f%%:*}; done
curl -s https://api.figshare.com/v2/articles/3385789 | python -c "import sys,json;[print(f['name'],f['download_url']) for f in json.load(sys.stdin)['files']]" > bradbury/modesto_files.txt
while read n u; do u=${u%$''}; get "$u" "bradbury/modesto/$n"; done < bradbury/modesto_files.txt
for f in PV08.z01 PV08.z02 PV08.zip; do get "https://zenodo.org/records/5171712/files/$f?download=1" "jiang/$f"; done
echo "ALL DONE"

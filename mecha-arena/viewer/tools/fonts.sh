#!/bin/bash
# 改了画面上的中文以后跑一次：从完整字体里只挑出用到的字。要先 pip install fonttools brotli
cd "$(dirname "$0")/.." || exit 1; N=node_modules/@fontsource; G=$(mktemp)
[ -f ../mecha/parts.py ] || { echo "找不到 ../mecha/parts.py，零件名的字会缺"; exit 1; }
cat src/*.js src/page.html ../mecha/parts.py 2>/dev/null > "$G"; echo '陪练起手模板示例霜刃赤蝎甲乙丙丁苍隼铁砧红蓝左右方号机一二三四五六七八九十 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz .,:;!?%+-×→·/|()' >> "$G"
for w in 500 900; do python3 -m fontTools.subset $N/noto-sans-sc/files/noto-sans-sc-chinese-simplified-$w-normal.woff2 --text-file="$G" --flavor=woff2 --output-file=fonts/MASans$w.woff2 --layout-features='*'; done
cp $N/barlow-condensed/files/barlow-condensed-latin-600-normal.woff2 fonts/MACond600.woff2; cp $N/barlow-condensed/files/barlow-condensed-latin-700-italic.woff2 fonts/MACondI700.woff2; ls -la fonts; rm -f "$G"

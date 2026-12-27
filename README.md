# 糸遣い

操り人形と戦う弾幕ゲームです。『UNDERTALE』のボス戦を参考に、PythonとPygameで作りました。

[Windows版をダウンロード](https://github.com/yotamaaikich/after-save/releases/latest/download/AfterSave.exe)

![人形の糸をほどいてビームをよける様子](docs/battle.gif)

## 遊び方

矢印キーでコマンドを選び、Zで決定、Xで戻ります。Cで一時停止とキー設定ができます。

「攻撃」を選んだら、もう一度Zを押して青い針を止めます。真ん中に近いほどダメージが大きくなりますが、最初の一発だけは必ずよけられます。

攻撃せずにクリアすることもできます。「行動」で人形の左右の腕と胴体の糸をほどき、最後に「解放」を選びます。HPが少なくなったら「道具」で回復できます。

相手のターンは矢印キーで青い星を動かして、ビームをよけます。赤い線が白く光る前に線から離れてください。Shiftを押しながら動くと速度が落ちます。

ビームは6種類あります。通常モードの3ターン目に出てくる[「巻き戻し」](attacks.py#L80-L89)では、星が通った場所に赤い点が5つ残ります。最後に付いた点から順にビームが飛んできます。

## Pythonで動かす場合

[ソースコード](https://github.com/yotamaaikich/after-save/archive/refs/heads/main.zip)を展開し、`main.py` があるフォルダで実行します。

```sh
python -m pip install -r requirements.txt
python main.py
```

Windows、Python 3.12、pygame-ce 2.5.9で動作確認しました。

フォントは [DotGothic16](https://fonts.google.com/specimen/DotGothic16)（[ライセンス](assets/OFL.txt)）、BGMはOpenAI Soundで作成した曲を使っています。

# PUPPETALE

「不気味な人形」と戦う弾幕ゲームです。『UNDERTALE』のボス戦を参考に、PythonとPygameで作りました。

[Windows版をダウンロード](https://github.com/yotamaaikich/after-save/releases/latest/download/PUPPETALE.exe)

## 遊び方

英文が終わると、いきなり人形が撃ってきます。Zで次の行に進み、Xでスキップできます。最初の攻撃をしのいだ後で負けると、再戦時の台詞が変わります。

矢印キーで青い星を動かします。赤い線が出たら、白いビームが来る前に線から離れます。水色の糸だけは、止まっていれば当たりません。Shiftを押しながら動くと速度が落ちます。

ビームに触れ続けると、HPが少しずつ削られます。ゲージの紫の部分は、ビームから抜けた後も減っていく分です。

戦闘中は矢印キーでコマンドを選び、Zで決定、Xで戻ります。Cで一時停止とキー設定ができます。

「攻撃」を選んだら、もう一度Zを押して青い針を止めます。真ん中に近いほどダメージが大きくなりますが、最初の一発だけは必ずよけられます。

攻撃せずにクリアすることもできます。「行動」で人形の左右の腕と胴体の糸をほどき、最後に「解放」を選びます。HPが少なくなったら「道具」で回復できます。

4回目の攻撃「糸車」では、ビームがだんだん速く回ります。外側を大回りすると追いつかれるので、中心に少し寄って反時計回りに動くとよけやすいです。

## Pythonで動かす場合

[ソースコード](https://github.com/yotamaaikich/after-save/archive/refs/heads/main.zip)を展開し、`main.py` があるフォルダで実行します。

```sh
python -m pip install -r requirements.txt
python main.py
```

Windows、Python 3.12、pygame-ce 2.5.9で動作確認しました。

フォントはDotGothic16、BGMはOpenAI Soundで作成したものを使用しています。

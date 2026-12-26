# 糸遣い

十字棒の下で、木片をつないだ人形が揺れています。攻撃で倒すか、糸をほどいて自由にするか。糸遣いとの一戦だけを遊べる、Python製の弾幕ゲームです。

![人形の糸をほどき、予告線を見て交差ビームをよけるプレイ映像](docs/battle.gif)

## 起動

Windowsでは [AfterSave.exe](https://github.com/yotamaaikich/after-save/releases/latest/download/AfterSave.exe) をダウンロードして起動できます。

ソースから動かす場合は、[ZIP](https://github.com/yotamaaikich/after-save/archive/refs/heads/main.zip) を展開し、`main.py` があるフォルダで次の2行を実行します。動作確認には Windows、Python 3.12、pygame-ce 2.5.9 を使いました。

```sh
python -m pip install -r requirements.txt
python main.py
```

## 操作

| キー | 操作 |
| --- | --- |
| 矢印 | 項目を選ぶ、星を動かす |
| Z / Enter | 決定、攻撃のゲージを止める |
| X / Shift | 戻る、文章を一度に表示する。弾幕中は低速移動 |
| C / Ctrl | 一時停止、キーとゲームパッドの設定、リセット |
| F4 / M | 全画面の切り替え / 消音 |
| Esc 長押し | ゲームを終了する |

## 遊び方

起動するとすぐに戦闘が始まります。最初は「行動」を選んで、どの糸が張っているか読んでみてください。

- **攻撃**　水色の針を中央で止めるほど大きなダメージが入ります。初めの一撃だけは糸を引いてかわされます。
- **行動**　人形の左腕、右腕、胴体から、結び目をほどく場所を選びます。
- **道具**　あめ玉はHPを8、炭酸水は14回復します。それぞれ一度だけ使えます。
- **解放**　結び目を3か所ともほどいたら、人形を下ろして戦闘を終えられます。

相手のターンは5.6秒。赤い線はビームの予告です。線が出た時点で狙いが固定されるので、白く光る前に星を動かして逃げます。予告が重なるときは、先に出た線から離れるのがコツです。

## ビームの当たり判定

星の先端が光に触れても、中心から半径2ピクセルの範囲が無事なら通れます。斜めのビームでも同じ判定になるように、星とビームの中心線との最短距離を使っています。

[`attacks.py`](attacks.py) の `Beam.hits()` では、発射口を `(sx, sy)`、ビームの向きを表す長さ1のベクトルを `(dx, dy)` としています。星の位置 `(x, y)` から中心線までの距離は次の式で求められます。

```python
distance = abs((x - sx) * dy - (y - sy) * dx)
```

この距離が「ビームの幅の半分 ＋ 2」より小さく、かつ発射中ならダメージを受けます。交差点で2本同時に当たっても、0.82秒間は続けてダメージを受けません。

## 巻き戻し

6種類の攻撃のうち「巻き戻し」は、自分の動きによって次の攻撃が変わります。前半で星の位置を赤い点として5か所記録し、後半で最後の点から順にビームが狙ってきます。`Wave.rewind()` で座標をリストに `append()` し、逆順に `pop()` して取り出しています。

高難度では最初から「巻き戻し」が来ます。戦闘後に「高難度へ」を選ぶか、Cキーの「名前入力」で「ゼロ」か「ZERO」と入力すると挑戦できます。

## ファイル

| ファイル | 内容 |
| --- | --- |
| [main.py](main.py) | 起動、時間の管理、音 |
| [game.py](game.py) | 再戦、名前と設定の保存 |
| [battle.py](battle.py) | コマンド、HP、勝敗 |
| [attacks.py](attacks.py) | 6種類のビーム攻撃と当たり判定 |
| [screen.py](screen.py) | ドット絵、ゲージ、予告線とビームの描画 |
| [controls.py](controls.py) | キーとゲームパッドの割り当て |

Windowsでは、操作設定や難易度を `%LOCALAPPDATA%\AfterSave\save.json` に保存します。テストは `python -m unittest discover -s tests` で実行できます。

『UNDERTALE』のボス戦を参考に、コマンド選択と弾よけを交互に遊べるようにしました。フォントは [DotGothic16](https://fonts.google.com/specimen/DotGothic16)（[SIL Open Font License](assets/OFL.txt)）。BGMはOpenAI Soundで作成し、ループ用に編集しました。

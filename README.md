# 上書きのあとで

ゲームをロードしたら、さっきまで操作していた自分はどうなるんだろう。

やり直した日の記録が集まる街を舞台にした、短い弾幕RPGです。駄菓子屋の写真と、昨日の留守電。どちらを持って帰るか決めて、街の出口で糸遣いと戦います。

![対話を選んでから、相手の攻撃をよけるまで](docs/battle.gif)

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

名前は画面の文字を選んで6文字まで。いちばん上の行で上キーを押すと、下の「決定」がある行に移れます。

## 糸遣いとの戦い方

- **攻撃**　水色の針を中央で止めるほどダメージが大きくなります。ただ、初めの一撃はタイミングが合っても当たりません。
- **対話**　吹き出しの下に出る一文がヒントです。記憶が3つつながると「残す」を選べます。
- **道具**　あめ玉はHPを8、炭酸水は14回復します。それぞれ一度だけ使えます。

相手のターンは5.6秒。黄色い星の先端が弾に触れても大丈夫です。中心の半径2ピクセルだけに当たり判定があります。

## 「巻き戻し」の仕組み

弾幕の前半で、星が通った座標を赤い点として残します。後半は最後に通った点から順番に、上下左右に弾が飛びます。同じ場所で粘ると、そこからまとめて撃たれます。

[`attacks.py`](attacks.py) の `rewind()` では、前半に `self.path.append((self.x, self.y))` で座標を追加して、後半に `self.path.pop()` で末尾から取り出しています。弾を出す位置は毎回プレイヤーの動きで決まります。

## セーブとやり直し

街の選択が終わるたびに自動で保存します。戦闘中に終了したときは戦闘の最初からです。Windowsの保存先は `%LOCALAPPDATA%\AfterSave\save.json` です。

「リセット」で消えるのは進行中の記録です。会った回数や前回の結末は別に残り、次に会ったときのセリフが変わります。

<details>
<summary>結末と隠し要素のヒント</summary>

写真も留守電も残したまま、一度も攻撃せずに「残す」を選ぶと「集合写真」になります。両方を消して攻撃で勝ったときは「空き容量」です。その間にも、決着のつけ方で2通りの結末があります。

名前を「ゼロ」か「ZERO」にすると、初手から「巻き戻し」が来ます。対話の中身も変わります。

</details>

## ファイル

| ファイル | 内容 |
| --- | --- |
| [main.py](main.py) | ゲームの起動、時間の管理、音 |
| [story.py](story.py) | 名前入力、街での選択、セーブと周回 |
| [battle.py](battle.py) | コマンド、HP、会話と結末 |
| [attacks.py](attacks.py) | 6種類の弾幕と当たり判定 |
| [screen.py](screen.py) | ドット絵、文字、ゲージの描画 |
| [controls.py](controls.py) | キーとゲームパッドの割り当て |

戦闘やセーブのテストは `python -m unittest discover -s tests` で実行できます。

『UNDERTALE』の戦闘と、やり直しが物語に影響する仕組みを参考にしています。フォントは [DotGothic16](https://fonts.google.com/specimen/DotGothic16)（[SIL Open Font License](assets/OFL.txt)）。BGMはOpenAI Soundで作成し、ループ用に編集しました。

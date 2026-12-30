# twitter-miq
fxtwitterなどを活用しTwitterの投稿をMake it a quoteという名言のような形式にするコード

## 必要なもの

- Python 3.9以上
- フォント [M PLUS Rounded 1c](https://fonts.google.com/specimen/M+PLUS+Rounded+1c) の Regular

## セットアップ

```bash
pip install flask requests pillow
```

フォントを次の場所に置きます。

```
.
├── miq_app.py
└── fonts/
    └── MPLUSRounded1c-Regular.ttf
```

## 起動

```bash
python miq_app.py
```

ブラウザで http://127.0.0.1:5000 を開きます。

待ち受け先は環境変数で変更できます。

| 変数 | 初期値 | 内容 |
| --- | --- | --- |
| `MIQ_HOST` | `0.0.0.0` | 待ち受けアドレス |
| `MIQ_PORT` | `5000` | ポート番号 |

初期値の `0.0.0.0` では、同じネットワークの他の端末からもアクセスできます。自分のPCだけで使う場合は `MIQ_HOST=127.0.0.1` を指定してください。

## 使い方

1. 投稿URLを入力して「取得」を押します。
2. 内容を確認し、カラーかモノクロかを選びます。
3. 「Make it a Quote」を押すと画像ができます。

対応するURLは `x.com`、`twitter.com`、`fxtwitter.com`、`vxtwitter.com` です。

## API

### `GET /api/tweet?user=<ユーザー名>&id=<投稿ID>`

投稿データを返します。

### `POST /api/quote`

画像を生成します。

```bash
curl -X POST http://127.0.0.1:5000/api/quote \
  -H "Content-Type: application/json" \
  -d '{"user": "ユーザー名", "id": "投稿ID", "color": true}'
```

成功すると画像のURLが返ります。

```json
{"success": true, "url": "http://127.0.0.1:5000/generated/miq_....jpg", "color": true}
```

失敗した場合は `{"success": false, "error": "..."}` を返します。

投稿の本文や名前は、サーバーが [FxTwitter](https://github.com/FixTweet/FxTwitter) のAPIから取得します。クライアントからは指定できません。

## 公開するときの注意

- 生成した画像は `generated/` に残り続けます。定期的に削除してください。
- レート制限はありません。公開する場合はリバースプロキシなどで制限してください。
- 組み込みのFlaskサーバーは開発用です。本番では Gunicorn などを使ってください。

```bash
pip install gunicorn
gunicorn -b 127.0.0.1:5000 miq_app:app
```

- 画像右下の透かしは、`miq_app.py` の `WATERMARK` で変更できます。

ライセンス

Apache License 2.0

Copyright 2026 kakyu0630

M PLUS Rounded 1c フォントはこのライセンスの対象外で、SIL Open Font License 1.1 に従います。

- なお、このプロジェクトは今後更新されないので修正すべきとこなどありましたらフォークなどで対応お願いします。



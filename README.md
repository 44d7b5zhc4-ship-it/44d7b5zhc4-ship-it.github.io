# チャンピオンズ シングル環境メモ

ポケモンチャンピオンズのシングル対戦環境を毎週まとめる個人サイト。
書いてる人: しゅう（第3世代から対戦）。

- 公開URL: https://44d7b5zhc4-ship-it.github.io/
- データ: `data/report.json`（出典は各週ページに明記）
- 再生成: `python3 tools/build.py`

## コメントと「読者の声」

- コメント欄はアプリを使わず、GitHub Discussions へのリンク方式。
  リンク先: https://github.com/44d7b5zhc4-ship-it/44d7b5zhc4-ship-it.github.io/discussions
  （リポジトリの Settings → General → Features で Discussions が有効になっている必要がある）
- 週次更新のときは、新しい週のデータを作る前に上記 Discussions を確認する。
  前回レポート以降にコメントがあれば、件数と主な意見を短くまとめ、
  新しい週の要素に任意項目 `reader_comments_summary` として入れる。
  形式は文字列でも、`{"count": 件数, "summary": "要約"}` でも、
  `{"count": 件数, "items": ["意見1", "意見2"]}` でもよい。
  この項目がある週だけ、レポート末尾に「読者の声」欄が表示される。
- 要約に入れるのは意見の要点だけにする。荒らし・宣伝・個人情報
  （連絡先、実名、ID等）は除き、投稿者名も原則出さない。
  コメントが無い週は項目自体を入れない（欄は表示されない）。

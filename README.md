# 推し活カレンダー

Qu♡Aly と ЯiM:MiR の一般公開ライブ情報。時刻は日本時間。

- `calendar-data.json` が確認済みの公演・タイムテーブル・画像リンクの元データです。各公演は順に日付、グループ（q/r/b）、公演名、会場、開場／開演、料金、固定ID、チケットURL、任意の注記。確定した中止・延期は注記に記載し、取得漏れを理由に削除しません。
- 公開情報を確認したうえで元データを更新し、`python3 scripts/render-calendar.py`、続いて `python3 scripts/render-calendar.py --check` を実行します。生成した `index.html` と元データを同一コミットで main に反映します。静的表示とJS表示は同じデータから生成されます。
- GitHub Actions は毎時07分・37分に公開TimeTreeを確認し、比較用のJSONを保存します。公式X・主催者・チケット販売情報で照合する毎朝の更新タスクと分離しており、空の取得結果・エラーや未照合の候補でサイトを上書きしません。GitHub Pagesの設定変更・外部APIキー・有料APIは不要です。
- 手動でTimeTreeの比較用データを取る場合は、仮想環境に `timetree-exporter==1.0.0` を入れ、`python scripts/timetree-snapshot.py --output /tmp/timetree-candidates.json` を実行します。公開URLを取得するだけで、アカウント認証は使いません。

# gutenberg_data.json 監査 — 2026-09-25

> Agent-A1 · 完了定義：Fragments DB整理  
> 対象: `PocketFortune/gutenberg_data.json`  
> ルール正本: `scripts/gutenberg_clean.py`（分類は増やさない。切れとメタを落とす）  
> 数値詳細: `docs/gutenberg-audit-2026-09-25.json`

## 件数

| | 件数 |
|--|--|
| 監査前 | **192,096** |
| 残した | **92,909** |
| 落とした | **99,187** |

### 落とした内訳

| 理由 | 件数 | 扱い |
|------|------|------|
| 重複（本文正規化） | 93,649 | 先勝ち1件を残す |
| 途中切れ（末尾が文字 / `,;:—`） | 4,604 | 落とす |
| 短すぎ（40字未満 or 6語未満） | 578 | 落とす |
| ゴミメタ（Gutenberg / Author of / illustrated by 等） | 356 | 落とす |
| 出典欠け（author と title が両方プレースホルダ） | 0 | — |

## ルール（再実行）

```bash
python3 scripts/gutenberg_clean.py            # 監査のみ
python3 scripts/gutenberg_clean.py --apply    # JSON に適用
```

- フィールドは従来どおり `quote` / `title` / `author` のみ
- author の生没年 `(1811-1896)` と title の `Project Gutenberg's` は落とす（分類追加ではない）
- サーバ配信は `deploy/api.php` の同型フィルタ（`fragments_is_keepable`）が SQLite 側でも切れ・メタを捨てる

## 気配レキシコン（誤ヒット）

`PlaceLiteraryLexicon`（iOS / Android 同型）から、英語本文への誤爆が明らかな語を外した。

| 外した語 | 理由 |
|----------|------|
| English / British | コーパス全体が英語 |
| French / German / Spanish / Chinese | 言語名 |
| Indian | American Indian / Indian summer |
| Polish | 動詞 polish |
| Roman | Roman Catholic / roman type |
| Java | コーヒー等 |
| Turkey / Turkish | 鳥 |
| China（CN / HK） | 磁器 china |
| Cape / desert / Africa / African | 一般名詞・大陸 |
| Zealand | New Zealand に置換 |

## deploy/api.php と正本

| 場所 | 状態 |
|------|------|
| リポ正本 | `deploy/api.php`（今回フィルタ追加） |
| iCloud 旧コピー | `PocketFortune20260409/fragments_db/api.php` — 更新前はリポと同一。今は差分あり（フィルタ未反映） |
| 本番 GET | `https://lagado.jp/fragments/api.php` は PHP ソースではなく JSON を返す。著者に `Stowe, Harriet Beecher, 1811-1896` が残っており、**本番はまだ旧フィルタなし** |

本番反映は `deploy/api.php` をロリポップ `lagado.jp/fragments/api.php` へ上書きする（既存 RULES.md）。`gemini_secrets.php` は触っていない。

## 例（落としたもの）

- 切れ: `… asked point blank:` / `… Emma Mc` / `Funny old ge`
- メタ: `Author of “Paul Kelver,” “Three Men in a Boat,” etc., etc.`
- 短: `Saved at Clerkenwell, January 12th, 1889.`

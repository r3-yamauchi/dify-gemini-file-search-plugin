# gemini_file_search

**作成者:** r3-yamauchi
**バージョン:** 0.0.1
**タイプ:** tool

[English](https://github.com/r3-yamauchi/dify-gemini-file-search-plugin/blob/main/README.md) | 日本語

## 概要

`gemini_file_search` は、Google の Gemini File Search 機能を Dify ワークフローに統合するプラグインです。
ファイル検索ストアの管理と RAG（Retrieval-Augmented Generation）によるセマンティック検索を実現する 9 つのツールを提供します：

- **ストア管理**: ファイル検索ストアの作成、一覧表示、詳細確認、削除
- **ドキュメント取り込み**: 自動チャンク化と埋め込みによるファイルアップロード
- **ドキュメント可視化/衛生管理**: ストア内に保存されているファイルを一覧・詳細確認し、不要なものを削除
- **セマンティック検索**: インデックス化されたドキュメントへの質問と AI 生成回答（出典付き）

このプラグインのソースコードは [GitHub リポジトリ](https://github.com/r3-yamauchi/dify-gemini-file-search-plugin)で公開されています。

[![Ask DeepWiki](https://deepwiki.com/badge.svg)](https://deepwiki.com/r3-yamauchi/dify-gemini-file-search-plugin)

## 機能

### Tier 1: コア RAG 機能
- **ストア作成** (`create_store`): オプションの表示名で新しいファイル検索ストアを初期化
- **ファイルアップロード** (`upload_file`): 自動チャンク化、埋め込み、インデックス化によるファイルの直接アップロードとインポート
- **検索** (`search`): インデックス化されたドキュメントに対するセマンティック検索と AI 生成回答（出典付き）

### Tier 2: ストア管理
- **ストア一覧** (`list_stores`): プロジェクト内の全ファイル検索ストアを表示
- **ストアの詳細情報取得** (`get_store`): 特定のストアのプロパティとメタデータを確認
- **ストア削除** (`delete_store`): ストアとそのデータを完全に削除

### Tier 3: ドキュメント可視化
- **ファイル一覧** (`list_files`): 指定したファイル検索ストア内のドキュメントをページング付きで取得
- **ファイル詳細取得** (`get_file`): 単一ドキュメントの取り込み状態・メタデータ・タイムスタンプを確認
- **ファイル削除** (`delete_file`): ストア全体を削除せずに個別ドキュメントのみを削除

### 主要機能
- **自動チャンク化**: ファイルが自動的に最適なチャンクに分割される
- **カスタムメタデータ**: ドキュメントに検索可能なメタデータ（著者、日付、カテゴリなど）をタグ付け
- **メタデータフィルタリング**: フィルタ式を使用してドキュメントのサブセット内を検索
- **出典サポート**: AI 回答に元ドキュメントへの参照が含まれる
- **設定可能なチャンク化**: トークン制限とオーバーラップをカスタマイズして細かく制御
- **マルチモデル対応**: gemini-2.5-flash と gemini-2.5-pro に対応
- **同期的操作**: 長時間実行される操作は自動的に完了までポーリング

## 前提条件

- プラグインサポートが有効な Dify SaaS または自己ホスト版インスタンス
- [Google AI Studio](https://aistudio.google.com/app/apikey) から取得した Google Gemini API キー
- サポートされるファイル形式: PDF、TXT、DOCX、Markdown、コードファイルなど多数

## インストールとセットアップ

1. **プラグインのインストール**: Dify Marketplace からインストールするか、このパッケージを手動でアップロード
2. **プロバイダー認証情報の設定**:
   - **Gemini API Key**（必須）: Google AI Studio から取得した API キー
   - **Default Model**（オプション）: デフォルトは `gemini-2.5-flash`
3. **ツールノードの追加**: ワークフローにツールノードを追加し、以下で説明するパラメータを設定

## ツールパラメータ

### 1. ファイル検索ストアの作成 (`create_store`)

ドキュメント埋め込みを保存するための新しいファイル検索ストアを作成します。

| パラメータ | 必須 | 説明 |
| --- | --- | --- |
| `display_name` | ❌ | ストアのオプションの表示名 |

**戻り値**: ストア名（例: `fileSearchStores/abc123`）、表示名、作成タイムスタンプ

---

### 2. ファイルアップロード (`upload_file`)

自動チャンク化とインデックス化によるファイルのアップロードとインポート。

| パラメータ | 必須 | 説明 |
| --- | --- | --- |
| `file_search_store_name` | ✅ | ターゲットストア名（例: `fileSearchStores/abc123`） |
| `file` | ✅ | アップロードするファイル（PDF、TXT、DOCX、Markdown など） |
| `display_name` | ✅ | 出典に表示される一意の名前（検索結果に表示） |
| `custom_metadata` | ❌ | メタデータの JSON 配列 **または** リスト/辞書: `[{"key":"author","string_value":"John Doe"}]` |
| `max_tokens_per_chunk` | ❌ | チャンクあたりの最大トークン数（カスタムチャンク化） |
| `max_overlap_tokens` | ❌ | チャンク間の重複トークン数（カスタムチャンク化） |

**戻り値**: 操作ステータス、ストア名、表示名、完了詳細、`file_id`（ドキュメントのリソース名）

**メタデータの例**（JSON文字列でも、リスト/辞書をそのまま渡してもOK）:
```json
[
  {"key": "author", "string_value": "Robert Graves"},
  {"key": "year", "numeric_value": 1934},
  {"key": "category", "string_value": "historical-fiction"}
]
```

> **補足:** Gemini File Search では 1 ファイルあたり 100 MB の上限があります。本ツールはアップロード前にファイルサイズを検証し、制限を超える場合は即座にエラーを返します。

---

### 3. 検索 (`search`)

AI 生成回答によるセマンティック検索を実行。

| パラメータ | 必須 | 説明 |
| --- | --- | --- |
| `file_search_store_name` | ✅ | 検索対象ストア（例: `fileSearchStores/abc123`） |
| `query` | ✅ | 検索クエリまたは質問 |
| `model` | ❌ | モデルのオーバーライド（デフォルトはプロバイダー設定） |
| `metadata_filter` | ❌ | フィルタ式（例: `author="Robert Graves"`） |
| `include_citations` | ❌ | 出典情報を含めるか（デフォルト: `false`） |

**戻り値**: AI 生成回答、元ドキュメントへの参照を含む出典、グラウンディングメタデータ

**フィルタ構文の例**:
- `author="John Doe"` - 完全一致
- `year=2024` - 数値一致
- `category="fiction" AND year>2020` - 複合フィルタ

---

### 4. ストア一覧 (`list_stores`)

プロジェクト内の全ファイル検索ストアを一覧表示。

**パラメータ不要**

**戻り値**: ストア名、表示名、作成タイムスタンプを含むストアの配列

---

### 5. ストアの詳細情報取得 (`get_store`)

特定のストアの詳細情報を取得。

| パラメータ | 必須 | 説明 |
| --- | --- | --- |
| `file_search_store_name` | ✅ | 取得するストア名 |

**戻り値**: ストア名、表示名、作成時刻、更新時刻

---

### 6. ストア削除 (`delete_store`)

ファイル検索ストアとそのすべてのデータを完全に削除。

| パラメータ | 必須 | 説明 |
| --- | --- | --- |
| `file_search_store_name` | ✅ | 削除するストア名 |
| `force` | ❌ | ストアにドキュメントが含まれていても強制削除（デフォルト: `false`） |

**戻り値**: 削除ステータス

---

### 7. ファイル一覧 (`list_files`)

指定したファイル検索ストアに現在保存されているドキュメントを一覧表示します。

| パラメータ | 必須 | 説明 |
| --- | --- | --- |
| `file_search_store_name` | ✅ | ドキュメントを保持するストア名（例: `fileSearchStores/abc123`） |
| `page_size` | ❌ | 1〜100 のページサイズ。未指定時は API デフォルト。 |
| `page_token` | ❌ | 前回レスポンスの `next_page_token` を指定すると続きを取得可能 |

**戻り値**: ドキュメントの配列（名前・表示名・状態・サイズ・タイムスタンプ）、件数、`next_page_token`

---

### 8. ファイル詳細取得 (`get_file`)

単一ドキュメントのメタデータと取り込み状態を取得します。

| パラメータ | 必須 | 説明 |
| --- | --- | --- |
| `file_search_store_name` | ✅ | ドキュメントを含むストア名 |
| `document_name` | ❌ | `list_files` が返す完全なドキュメントリソース名（推奨） |
| `document_id` | ❌ | `document_name` を持たない場合の ID（`documents/` プレフィックスの有無は任意） |

> **メモ:** `document_name` か `document_id` のいずれか一方を指定してください。両方指定された場合は `document_name` が優先されます。

**戻り値**: ドキュメントのメタデータ（状態・サイズ・タイムスタンプ・カスタムメタデータ）

---

### 9. ファイル削除 (`delete_file`)

ストア全体を削除せずに、特定のドキュメントだけを削除します。

| パラメータ | 必須 | 説明 |
| --- | --- | --- |
| `file_search_store_name` | ✅ | ドキュメントを含むストア名 |
| `document_name` | ❌ | `list_files` が返す完全なドキュメントリソース名（推奨、指定時は document_id より優先） |
| `document_id` | ❌ | 完全なリソース名がない場合のドキュメント ID |
| `confirm` | ✅ | 誤削除防止のため必ず `true` に設定する必要があります |
| `force` | ❌ | ドキュメントが使用中でも強制削除する場合に `true` |

**戻り値**: ストア名・ドキュメント名・強制削除の有無を含む削除ステータス

---

## ワークフロー例

### 例 1: ドキュメントのアップロードと検索

```yaml
nodes:
  - type: tool
    name: create_my_store
    tool: create_store
    parameters:
      display_name: "製品ドキュメント"

  - type: tool
    name: upload_manual
    tool: upload_file
    parameters:
      file_search_store_name: "{{create_my_store.store_name}}"
      file: "{{pdf_input}}"
      display_name: "ユーザーマニュアル v2.0"
      custom_metadata: '[{"key":"version","string_value":"2.0"},{"key":"type","string_value":"manual"}]'

  - type: tool
    name: search_docs
    tool: search
    parameters:
      file_search_store_name: "{{create_my_store.store_name}}"
      query: "パスワードをリセットする方法は？"
      include_citations: false
```

### 例 2: メタデータフィルタを使用した検索

```yaml
nodes:
  - type: tool
    name: search_filtered
    tool: search
    parameters:
      file_search_store_name: "fileSearchStores/my-kb-123"
      query: "最新の機能は何ですか？"
      metadata_filter: 'version="2.0" AND type="manual"'
```

### 例 3: ストア管理

```yaml
nodes:
  - type: tool
    name: list_all_stores
    tool: list_stores

  - type: tool
    name: get_specific_store
    tool: get_store
    parameters:
      file_search_store_name: "fileSearchStores/abc123"

  - type: tool
    name: cleanup_old_store
    tool: delete_store
    parameters:
      file_search_store_name: "fileSearchStores/old-store-456"
      force: true
```

---

## サポートされるファイル形式

Gemini File Search は以下を含む幅広いファイル形式に対応しています：

- **ドキュメント**: PDF、DOCX、ODT、TXT、Markdown、RTF
- **スプレッドシート**: XLSX、CSV、TSV
- **プレゼンテーション**: PPTX
- **コード**: Python、JavaScript、Java、C++、Go、Rust など多数
- **データ**: JSON、XML、YAML、SQL

完全なリストは [Gemini API ドキュメント](https://ai.google.dev/gemini-api/docs/file-search?hl=ja)を参照してください。

---

## レート制限とクォータ

- **最大ファイルサイズ**: ドキュメントあたり 100 MB
- **プロジェクトあたりのストア数**: 10
- **合計ストレージ**（階層依存）:
  - 無料: 1 GB
  - Tier 1: 10 GB
  - Tier 2: 100 GB
  - Tier 3: 1 TB
- **推奨ストアサイズ**: 最適な取得レイテンシのため、ストアあたり 20 GB 未満

---

## 料金

- **インデックス作成**: 100 万トークンあたり $0.15（[埋め込み料金](https://ai.google.dev/gemini-api/docs/pricing?hl=ja#gemini-embedding)に基づく）
- **ストレージ**: 無料
- **クエリ時の埋め込み**: 無料
- **取得されたドキュメントトークン**: 通常の[コンテキストトークン](https://ai.google.dev/gemini-api/docs/tokens?hl=ja)として課金

---

## トラブルシューティング

| エラー | 解決策 |
| --- | --- |
| **API キーが無効** | プロバイダー設定で Gemini API キーを確認 |
| **クォータ超過** | API 使用制限を確認し、必要に応じて階層をアップグレード |
| **ストアが見つからない** | `list_stores` を使用してストア名が存在することを確認 |
| **ファイルアップロードのタイムアウト** | 大きなファイルは時間がかかる場合があります。操作のポーリングが自動的に処理します |
| **メタデータフィルタの構文エラー** | 正しい構文を使用: 文字列は `key="value"`、数値は `key=123` |

---

## プライバシーポリシー

データ処理とセキュリティの詳細については [PRIVACY.md](../PRIVACY.md) を参照してください。

### データ処理

このプラグインは以下を処理します：
1. **ファイル**: アップロードされたドキュメントはチャンク化と埋め込みのために Gemini API に送信されます
2. **API 認証情報**: Gemini API キーはプラグイン設定に安全に保存されます
3. **ストア ID**: ファイル検索ストア名は埋め込みの整理に使用されます

### ストレージ

- アップロードされたファイル（Files API 経由）は 48 時間後に削除されます
- ファイル検索ストアのデータは手動で削除されるまで保持されます
- プラグインによってローカルにデータは保存されません

### セキュリティ

- すべての API 通信は HTTPS 暗号化を使用します
- API キーは Dify の認証情報管理システムによって安全に保存されます

---

## ライセンス

このプロジェクトは [MIT ライセンス](../LICENSE)の下でリリースされています。

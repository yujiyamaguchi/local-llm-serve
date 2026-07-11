# エージェント向けルール（local-llm-serve）

- **このリポの責務はサーバ起動だけ**: profiles + `llm-serve` CLI。合成プロンプトや学習は置かない
- **環境は uv**: `uv sync` / `uv run llm-serve`（利用者は `uv tool install git+...` でも可）
- **コメントは日本語**
- **コミットはユーザー依頼時のみ**
- プロファイル追加時は `src/local_llm_serve/profiles.yaml` に追記し、README の表も更新する
- コンテナ名は `local-llm-*`、ポートは既存表と衝突させない
- 秘密情報・個人パス・モデル重みをコミットしない（NOTICE.md 参照）

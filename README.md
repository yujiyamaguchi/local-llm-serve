# local-llm-serve

プロジェクト横断で使う **ローカル LLM 起動専用**ツール。

Docker 上の `llama.cpp` サーバ（OpenAI 互換 `/v1`）を、プロファイル YAML で start / stop する。
合成プロンプトや学習パイプラインはここには置かない（各アプリ側）。

ライセンス: [MIT](LICENSE)（モデル重みは別途。詳しくは [NOTICE.md](NOTICE.md)）

## 前提

- Docker + NVIDIA Container Toolkit（`--gpus all`）
- ホストに Hugging Face キャッシュ（既定 `~/.cache/huggingface`、`HF_HOME` 可）
- [uv](https://docs.astral.sh/uv/)

## インストール

公開リポジトリから（ローカルパス不要）:

```bash
uv tool install git+https://github.com/yujiyamaguchi/local-llm-serve
llm-serve list
```

開発・クローンする場合:

```bash
git clone https://github.com/yujiyamaguchi/local-llm-serve.git
cd local-llm-serve
uv sync
uv run llm-serve list
```

他プロジェクトの依存にする例（`pyproject.toml`）:

```toml
[project]
dependencies = [
  "local-llm-serve @ git+https://github.com/yujiyamaguchi/local-llm-serve",
]
```

## 使い方

```bash
llm-serve list
llm-serve start qwen3-32b-q4km
# → http://127.0.0.1:8006/v1

llm-serve models qwen3-32b-q4km
llm-serve status
llm-serve stop qwen3-32b-q4km
```

thinking を抑える例（Qwen3 / 3.5）:

```bash
llm-serve start qwen3-32b-q4km --reasoning-budget 0
```

クライアント側は通常どおり OpenAI SDK 等で:

- `base_url=http://127.0.0.1:<port>/v1`
- `api_key` はダミーで可
- `model` は `llm-serve models <name>` の id（またはプロファイルの `openai_model_id`）

## プロファイル

正本はパッケージ同梱の `profiles.yaml`（インストール後も CLI から参照）。

| キー | 既定ポート | メモ |
|------|------------|------|
| `gemma4-e4b-q4km` | 8000 | 煙テスト向き |
| `lfm2-24b-q8` | 8001 | |
| `gemma4-e4b-q8` | 8002 | |
| `gemma4-26b-a4b-q4` | 8003 | |
| `gemma4-26b-a4b-q6` | 8004 | 実体は Q8_0 |
| `gemma4-31b-q4` | 8005 | |
| `qwen3-32b-q4km` | 8006 | 多くの合成の本命候補 |
| `qwen35-27b-q4km` | 8007 | |
| `qwen35-35b-a3b-q8` | 8008 | VRAM 注意 |
| `glm-4.7-flash-udq6xl` | 8009 | ローカル GGUF が必要 |

コンテナ名は `local-llm-*`。同名コンテナが残っている場合は `docker rm -f <名前>` してから start。

別 YAML を使う場合:

```bash
export LOCAL_LLM_PROFILES=/path/to/profiles.yaml
# または
llm-serve --profiles /path/to/profiles.yaml list
```

## host_gguf_path（GLM など）

`-hfr` 直ダウンロードが不安定なモデルは、次のいずれかに GGUF を置く。

- 既定: `~/.local/share/local-llm-serve/models/`
- または環境変数 `LOCAL_LLM_MODELS_DIR`
- またはプロファイルに絶対パス

```bash
mkdir -p ~/.local/share/local-llm-serve/models
ln -s ~/.cache/huggingface/hub/models--unsloth--GLM-4.7-Flash-GGUF/snapshots/<rev>/GLM-4.7-Flash-UD-Q6_K_XL.gguf \
  ~/.local/share/local-llm-serve/models/GLM-4.7-Flash-UD-Q6_K_XL.gguf
```

## 他プロジェクトからの使い方

1. 上記のとおり `llm-serve` を入れる（git URL）  
2. サーバを起動する  
3. アプリは `http://127.0.0.1:<port>/v1` だけを見る  
4. 「どのプロファイルを本命にするか」は各プロジェクトの docs に書く  

VRAM は 1 GPU 想定。他の GPU ジョブ（学習など）と同時に回さない。

## スコープ外

- 合成データ生成・検証
- ベンチマーク・実験ディレクトリ掃除
- クラウド API
- モデル重みの再配布

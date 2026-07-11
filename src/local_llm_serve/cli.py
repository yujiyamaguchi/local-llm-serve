#!/usr/bin/env python3
"""Docker 上の llama-server をプロファイル定義で起動・停止する CLI。"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from local_llm_serve.profiles import (
    DEFAULT_PROFILES_PATH,
    load_profiles,
    models_dir,
)
from local_llm_serve.reasoning import append_llama_reasoning_budget

HF_MOUNT_CONTAINER = "/root/.cache/huggingface"


def profile_or_exit(profiles: dict[str, Any], name: str) -> dict[str, Any]:
    p = profiles.get(name)
    if p is None:
        keys = ", ".join(sorted(profiles.keys()))
        sys.stderr.write(f"不明なプロファイル: {name}\n利用可能: {keys}\n")
        raise SystemExit(2)
    if not isinstance(p, dict):
        raise SystemExit(f"プロファイル {name} の形式が不正です。")
    return p


def hf_cache_host_path() -> str:
    return os.environ.get("HF_HOME") or os.path.expanduser("~/.cache/huggingface")


def resolve_host_gguf(host_gguf: str) -> Path:
    """絶対パスはそのまま。相対パスは LOCAL_LLM_MODELS_DIR（または既定 models ディレクトリ）基準。"""
    host_path = Path(host_gguf).expanduser()
    if host_path.is_absolute():
        return host_path
    # profiles に models/foo.gguf と書いてある場合はファイル名だけ使う
    name = host_path.name
    return (models_dir() / name).resolve()


def docker_cmd_start(
    prof: dict[str, Any],
    *,
    host_port: int,
    reasoning_budget: int | None = None,
) -> list[str]:
    name = prof["container_name"]
    image = prof["image"]
    cport = int(prof["container_port"])
    repo = prof.get("hf_repo")
    gguf = prof.get("hf_gguf_file")
    host_gguf = prof.get("host_gguf_path")
    base_extra = prof.get("llama_server_extra_args") or []
    if not isinstance(base_extra, list):
        raise ValueError("llama_server_extra_args は文字列のリストである必要があります。")
    rb = reasoning_budget
    if rb is None and prof.get("reasoning_budget") is not None:
        rb = int(prof["reasoning_budget"])
    extra = append_llama_reasoning_budget([str(x) for x in base_extra], rb)
    inner = ["--host", "0.0.0.0", "--port", str(cport)]
    vols: list[str] = []
    if host_gguf:
        host_path = resolve_host_gguf(str(host_gguf))
        if not host_path.is_file():
            raise FileNotFoundError(
                f"host_gguf_path が見つかりません: {host_path}\n"
                f"LOCAL_LLM_MODELS_DIR（既定: {models_dir()}）に GGUF を置くか、"
                "絶対パスを指定してください（README 参照）。"
            )
        container_gguf = "/models/model.gguf"
        vols.extend(["-v", f"{host_path}:{container_gguf}:ro"])
        inner.extend(["--model", container_gguf])
    else:
        if not repo or not gguf:
            raise ValueError("host_gguf_path 未指定時は hf_repo と hf_gguf_file が必要です。")
        inner.extend(["-hfr", str(repo), "-hff", str(gguf)])
    inner.extend(str(x) for x in extra)
    return [
        "docker",
        "run",
        "-d",
        "--gpus",
        "all",
        "-p",
        f"{host_port}:{cport}",
        "--name",
        name,
        *vols,
        "-v",
        f"{hf_cache_host_path()}:{HF_MOUNT_CONTAINER}",
        image,
        *inner,
    ]


def cmd_start(args: argparse.Namespace) -> None:
    profiles = load_profiles(args.profiles)
    prof = profile_or_exit(profiles, args.name)
    host_port = args.port if args.port is not None else int(prof["default_host_port"])
    argv = docker_cmd_start(
        prof,
        host_port=host_port,
        reasoning_budget=args.reasoning_budget,
    )
    print("実行:", " ".join(argv))
    try:
        subprocess.run(argv, check=True, text=True, capture_output=False)
    except subprocess.CalledProcessError as e:
        sys.stderr.write(f"docker run 失敗 (exit {e.returncode})\n")
        raise SystemExit(e.returncode) from e
    print(f"起動しました。host_port={host_port} base_url=http://127.0.0.1:{host_port}/v1")
    print("モデル id の確認: uv run llm-serve models", args.name)


def cmd_stop(args: argparse.Namespace) -> None:
    profiles = load_profiles(args.profiles)
    prof = profile_or_exit(profiles, args.name)
    name = prof["container_name"]
    subprocess.run(["docker", "rm", "-f", name], check=False)


def cmd_status(args: argparse.Namespace) -> None:
    profiles = load_profiles(args.profiles)
    if args.name:
        prof = profile_or_exit(profiles, args.name)
        names = [prof["container_name"]]
    else:
        names = [p["container_name"] for p in profiles.values() if isinstance(p, dict)]
    for n in names:
        insp = subprocess.run(
            [
                "docker",
                "inspect",
                "-f",
                "{{.State.Status}}\t{{.Config.Image}}",
                n,
            ],
            text=True,
            capture_output=True,
        )
        if insp.returncode != 0:
            print(f"{n}\t(コンテナなし)")
            continue
        ps = subprocess.run(
            ["docker", "ps", "-a", "--filter", f"name={n}", "--format", "{{.Ports}}"],
            text=True,
            capture_output=True,
        )
        ports = ((ps.stdout or "").strip().splitlines() or [""])[0]
        print(f"{n}\t{insp.stdout.strip()}\t{ports}")


def cmd_logs(args: argparse.Namespace) -> None:
    profiles = load_profiles(args.profiles)
    prof = profile_or_exit(profiles, args.name)
    name = prof["container_name"]
    log_argv = ["docker", "logs"]
    if args.follow:
        log_argv.append("-f")
    log_argv.append(name)
    os.execvp("docker", log_argv)


def cmd_list(args: argparse.Namespace) -> None:
    profiles = load_profiles(args.profiles)
    for name, prof in sorted(profiles.items()):
        if not isinstance(prof, dict):
            continue
        port = prof.get("default_host_port", "?")
        mid = prof.get("openai_model_id", "")
        print(f"{name}\tport={port}\tmodel={mid}")


def cmd_models(args: argparse.Namespace) -> None:
    profiles = load_profiles(args.profiles)
    prof = profile_or_exit(profiles, args.name)
    host_port = args.port if args.port is not None else int(prof["default_host_port"])
    url = f"http://127.0.0.1:{host_port}/v1/models"
    req = urllib.request.Request(
        url, headers={"Authorization": "Bearer dummy"}, method="GET"
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            body = resp.read().decode("utf-8")
    except urllib.error.URLError as e:
        sys.stderr.write(f"/v1/models 取得失敗: {e}\n")
        raise SystemExit(1) from e
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        sys.stderr.write(f"JSON ではありません: {body[:500]}\n")
        raise SystemExit(1)
    print(json.dumps(data, ensure_ascii=False, indent=2))
    expected = prof.get("openai_model_id")
    if expected:
        ids = [m.get("id") for m in data.get("data") or [] if isinstance(m, dict)]
        if expected not in ids and ids:
            sys.stderr.write(
                f"注意: profiles.yaml の openai_model_id ({expected}) が "
                f"/v1/models の id 一覧 ({ids}) に無い場合があります。"
                f" 生成前に --model を合わせてください。\n"
            )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="llama-server（Docker）の起動・停止・確認（プロジェクト横断）"
    )
    parser.add_argument(
        "--profiles",
        type=Path,
        default=None,
        help=f"プロファイル YAML（既定: {DEFAULT_PROFILES_PATH} または LOCAL_LLM_PROFILES）",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_list = sub.add_parser("list", help="プロファイル一覧")
    p_list.set_defaults(func=cmd_list)

    p_start = sub.add_parser("start", help="コンテナをバックグラウンド起動")
    p_start.add_argument("name", help="プロファイル名（profiles.yaml のキー）")
    p_start.add_argument(
        "--port",
        type=int,
        default=None,
        metavar="P",
        help="ホスト側ポート（未指定時は YAML の default_host_port）",
    )
    p_start.add_argument(
        "--reasoning-budget",
        type=int,
        default=None,
        metavar="N",
        help="llama-server --reasoning-budget（0=オフ, N>0=思考トークン上限）",
    )
    p_start.set_defaults(func=cmd_start)

    p_stop = sub.add_parser("stop", help="コンテナを停止・削除")
    p_stop.add_argument("name", help="プロファイル名")
    p_stop.set_defaults(func=cmd_stop)

    p_status = sub.add_parser("status", help="コンテナ状態を表示")
    p_status.add_argument("name", nargs="?", default=None, help="省略時は全プロファイル分")
    p_status.set_defaults(func=cmd_status)

    p_logs = sub.add_parser("logs", help="docker logs（-f で追従）")
    p_logs.add_argument("name", help="プロファイル名")
    p_logs.add_argument("-f", "--follow", action="store_true", help="フォロー")
    p_logs.set_defaults(func=cmd_logs)

    p_models = sub.add_parser("models", help="/v1/models を取得して表示")
    p_models.add_argument("name", help="プロファイル名")
    p_models.add_argument(
        "--port",
        type=int,
        default=None,
        metavar="P",
        help="ホスト側ポート（未指定時は YAML の default_host_port）",
    )
    p_models.set_defaults(func=cmd_models)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()

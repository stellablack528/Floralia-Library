"""Preflight and start the local Floralia atlas."""

import argparse
import errno
import importlib
import json
from pathlib import Path
import socket
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
ENCODER = ROOT / "models/bioclip/encoder"
GALLERY = ROOT / "models/bioclip/index.json"
TEXT = ROOT / "models/bioclip/taxa_text_index.npz"
BLOOM = ROOT / "models/experiments/floralia-bloom25/best.pt"
BIOCLIP_REVISION = "ce901ab3c6a913f9e9ef94ce6d27761069f4f01c"
BIOCLIP_FILES = ["open_clip_config.json", "open_clip_pytorch_model.bin"]


def run(script, *args):
    return subprocess.run([sys.executable, "-B", "-X", "utf8", str(ROOT / "src" / script), *map(str, args)], cwd=ROOT, check=True)


def select_port(port, automatic):
    with socket.socket() as listener:
        try:
            listener.bind(("127.0.0.1", port))
            return port
        except OSError as exc:
            if not automatic or not (exc.errno == errno.EADDRINUSE or getattr(exc, "winerror", None) == 10048):
                raise ValueError(f"端口 {port} 无法使用。请停止占用端口的程序，或指定 --port 8513 / --auto-port。") from exc
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        alternate = listener.getsockname()[1]
    print(f"端口 {port} 已占用，本次使用 http://127.0.0.1:{alternate}/\n"
          f"个人花谱按端口保存。已导出备份时，可打开 http://127.0.0.1:{alternate}/#/history?restore=1 导入 JSON。",
          flush=True)
    return alternate


def install_dependencies():
    command = [sys.executable, "-m", "pip", "install", "-r", str(ROOT / "requirements.txt")]
    if subprocess.run(command, cwd=ROOT, check=False).returncode:
        raise ValueError("依赖安装失败。可设置 PIP_INDEX_URL、PIP_EXTRA_INDEX_URL、PIP_TIMEOUT 或 PIP_RETRIES 后重试。"
                         "若缺少 pip，先运行 python -m ensurepip。详见 docs/beta-quickstart.md。")


def encoder_ready(encoder):
    weights = ("open_clip_pytorch_model.bin", "open_clip_model.safetensors")
    return (encoder / BIOCLIP_FILES[0]).is_file() and any((encoder / name).is_file() for name in weights)


def download_encoder(encoder):
    from huggingface_hub import snapshot_download

    print("正在下载 BioCLIP，已完成的文件可在重试时复用…", flush=True)
    try:
        snapshot_download("imageomics/bioclip", revision=BIOCLIP_REVISION, local_dir=encoder,
                          allow_patterns=BIOCLIP_FILES, token=False, max_workers=2)
    except (OSError, ValueError, RuntimeError, ImportError) as exc:
        raise ValueError(f"BioCLIP 下载失败（{type(exc).__name__}）。可设置 HF_ENDPOINT、"
                         "HF_HUB_DOWNLOAD_TIMEOUT、HF_HUB_ETAG_TIMEOUT 后重跑；"
                         "也可用 --encoder 指向已下载目录。详见 docs/beta-quickstart.md。") from exc


def main():
    parser = argparse.ArgumentParser(description="启动 Floralia 42 类馆藏和 1,000 种广谱识花。")
    parser.add_argument("--port", type=int, default=8501)
    parser.add_argument("--auto-port", action="store_true", help="默认端口被占用时自动选用空闲端口")
    parser.add_argument("--install-deps", action="store_true", help="启动前安装依赖，使用当前环境中的 pip 配置")
    parser.add_argument("--download-model", action="store_true", help="缺少 BioCLIP 时下载固定版本，可用 HF_ENDPOINT 配置镜像")
    parser.add_argument("--knowledge-db", type=Path, default=ROOT / "data/knowledge/floralia.sqlite3")
    parser.add_argument("--checkpoint", type=Path, help="已有的 Bloom 25 检查点路径")
    parser.add_argument("--encoder", type=Path, default=ENCODER)
    parser.add_argument("--gallery-index", type=Path, default=GALLERY)
    parser.add_argument("--taxa-index", type=Path, default=TEXT)
    parser.add_argument("--rebuild-indexes", action="store_true")
    parser.add_argument("--prepare-only", action="store_true", help="检查依赖并生成缺失的索引后退出")
    parser.add_argument("--bioclip-only", action="store_true", help="直接使用 BioCLIP 识花")
    args = parser.parse_args()
    if sys.version_info[:2] != (3, 12):
        parser.exit(1, "完整模式需要 Python 3.12。请使用 .venv 或设置 FLORALIA_PYTHON。\n")
    if not 1 <= args.port <= 65535:
        parser.exit(1, "端口须在 1–65535 之间。\n")
    try:
        if not args.prepare_only:
            args.port = select_port(args.port, args.auto_port)
        if args.install_deps:
            install_dependencies()
        for module in ("torch", "torchvision", "PIL", "numpy", "open_clip"):
            try:
                importlib.import_module(module)
            except (ImportError, OSError, RuntimeError) as exc:
                raise ValueError(f"依赖 {module} 无法加载。请在 Python 3.12 虚拟环境中用 --install-deps 重试。"
                                 "国内网络配置见 docs/beta-quickstart.md。") from exc
        if args.download_model and not encoder_ready(args.encoder):
            download_encoder(args.encoder.resolve())
        if not encoder_ready(args.encoder):
            raise ValueError("BioCLIP 权重尚未准备。请用 --download-model 获取固定版本，或用 --encoder 指定已有目录。")
        gallery_ready = args.gallery_index.is_file()
        if gallery_ready:
            metadata = json.loads(args.gallery_index.read_text(encoding="utf-8-sig"))
            matrix = metadata.get("matrix", {}).get("file")
            gallery_ready = isinstance(matrix, str) and Path(matrix).name == matrix and (args.gallery_index.parent / matrix).is_file()
        if args.rebuild_indexes or not gallery_ready:
            print("正在构建馆藏索引…", flush=True)
            run("build_bioclip_index.py", "--encoder", args.encoder.resolve(), "--index", args.gallery_index.resolve())
        if args.rebuild_indexes or not (args.taxa_index.is_file() and args.taxa_index.with_suffix(".json").is_file()):
            print("正在构建 1,000 种广谱索引…", flush=True)
            run("build_taxa_text_index.py", "--encoder", args.encoder.resolve(), "--output", args.taxa_index.resolve())
        if args.prepare_only:
            print("本机索引已准备好。")
            return
        flags = ["--require-atlas", "--port", args.port, "--knowledge-db", args.knowledge_db.resolve(),
                 "--bioclip-encoder", args.encoder.resolve(), "--bioclip-index", args.gallery_index.resolve(),
                 "--taxa-index", args.taxa_index.resolve()]
        if args.bioclip_only or (args.checkpoint is None and not BLOOM.is_file()):
            print("以 BioCLIP 直接提供 42 类馆藏和 1,000 种广谱识花。已有 Bloom 25 权重可另行配置。", flush=True)
            flags.append("--bioclip-only")
        else:
            checkpoint = (args.checkpoint or BLOOM).resolve()
            if not checkpoint.is_file() or not checkpoint.with_suffix(".sha256").is_file():
                raise ValueError("请同时放置已有的 Bloom 25 best.pt 与 best.sha256。")
            flags.extend(("--checkpoint", checkpoint))
        sys.path.insert(0, str(ROOT / "src"))
        from serve_floralia import main as serve

        sys.argv = ["serve_floralia.py", *map(str, flags)]
        serve()
    except (OSError, ValueError) as exc:
        parser.exit(1, f"启动检查失败。{exc}\n")
    except subprocess.CalledProcessError as exc:
        parser.exit(exc.returncode if exc.returncode > 0 else 1,
                    "完整模式启动中断。请检查上方提示，索引不匹配时可用 --rebuild-indexes。\n")
    except KeyboardInterrupt:
        print("Floralia 服务已停止。")


if __name__ == "__main__":
    main()

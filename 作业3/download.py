"""按固定清单下载 12 份巨潮资讯 PDF 和 BGE 推理文件。"""

import hashlib
import json
import time
from pathlib import Path

import requests

REPORTS = json.loads(Path("reports.json").read_text("utf8"))
MODEL = {
    "onnx/model_quantized.onnx": "15b717c382bcb518ba457b93ea6850ede7f4f1cd8937454aa06972366cd19bcc",
    "tokenizer.json": "48cea5d44424912a6fd1ea647bf4fe50b55ab8b1e5879c3275f80e339e8fae26",
}


def get(urls, dst, sha):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.is_file() and hashlib.sha256(dst.read_bytes()).hexdigest() == sha:
        print("OK", dst)
        return
    for url in urls:
        for attempt in range(2):
            try:
                r = requests.get(url, timeout=(12, 90))
                r.raise_for_status()
                if hashlib.sha256(r.content).hexdigest() != sha:
                    raise ValueError("SHA-256 不符，请核对来源或文件版本")
                dst.write_bytes(r.content)
                print("已下载", dst)
                return
            except (requests.RequestException, ValueError) as e:
                print(dst, type(e).__name__)
                time.sleep(1 + attempt)
    raise RuntimeError(f"{dst} 下载或校验失败，请检查网络和文件版本。")


if __name__ == "__main__":
    for report in REPORTS:
        get([report["url"]], Path("data/pdf") / (report["code"] + ".pdf"), report["sha256"])
    for path, sha in MODEL.items():
        get(
            [
                f"https://{host}/Xenova/bge-small-zh-v1.5/resolve/main/{path}"
                for host in ("huggingface.co", "hf-mirror.com")
            ],
            Path("data/model") / Path(path).name,
            sha,
        )

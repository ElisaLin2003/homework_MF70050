"""Windows 双击入口。已生成的索引可直接离线复用。"""

import json
import subprocess
import sys
import webbrowser
from pathlib import Path
from urllib.request import urlopen


def main():
    url = "http://127.0.0.1:8765"
    try:
        with urlopen(url + "/about", timeout=1) as f:
            if "贵州茅台" in json.load(f).get("reports", {}):
                webbrowser.open(url)
                return
    except (OSError, ValueError, AttributeError):
        pass
    if not all(
        Path(p).is_file()
        for p in (
            "data/vectors.npy",
            "data/bm25.json",
            "data/stats.json",
            "data/chunks.jsonl",
            "data/model/tokenizer.json",
            "data/model/model_quantized.onnx",
        )
    ):
        for step in ("download.py", "extract.py", "build.py", "evaluate.py"):
            subprocess.run([sys.executable, step], check=True)
    else:
        subprocess.run([sys.executable, "download.py"], check=True)
        if not Path("evaluation/results.json").is_file():
            subprocess.run([sys.executable, "evaluate.py"], check=True)
    subprocess.run([sys.executable, "app.py", "--open"], check=True)


if __name__ == "__main__":
    main()

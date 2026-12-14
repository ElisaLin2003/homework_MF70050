"""本地 BGE 向量和中文 BM25 倒排索引。"""

import json
import math
import re
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

DATA = Path("data")


def chunks():
    with (DATA / "chunks.jsonl").open(encoding="utf8") as f:
        return [json.loads(line) for line in f]


def tokens(text):
    for s in re.findall(r"[\u4e00-\u9fff]+|[a-z]+|\d+(?:\.\d+)?", text.lower()):
        if "\u4e00" <= s[0] <= "\u9fff":
            yield from s
            yield from (s[i : i + 2] for i in range(len(s) - 1))
        else:
            yield s


def bm25(texts, k1=1.5, b=0.75):
    tf = [Counter(tokens(t)) for t in texts]
    lengths = [sum(c.values()) for c in tf]
    avg = sum(lengths) / len(tf)
    postings = defaultdict(list)
    for i, terms in enumerate(tf):
        norm = k1 * (1 - b + b * lengths[i] / avg)
        for term, n in terms.items():
            postings[term].append([i, n * (k1 + 1) / (n + norm)])
    for post in postings.values():
        idf = math.log(1 + (len(tf) - len(post) + 0.5) / (len(post) + 0.5))
        for p in post:
            p[1] = round(p[1] * idf, 6)
    return postings


class Encoder:
    def __init__(self):
        opt = ort.SessionOptions()
        opt.intra_op_num_threads = 6
        opt.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        self.model = ort.InferenceSession(
            str(DATA / "model/model_quantized.onnx"), opt, providers=["CPUExecutionProvider"]
        )
        self.tok = Tokenizer.from_file(str(DATA / "model/tokenizer.json"))
        self.tok.enable_truncation(max_length=512)
        self.tok.enable_padding()

    def encode(self, batch):
        enc = self.tok.encode_batch(batch)
        ids = np.asarray([e.ids for e in enc], dtype=np.int64)
        mask = np.asarray([e.attention_mask for e in enc], dtype=np.int64)
        out = self.model.run(
            None, dict(input_ids=ids, attention_mask=mask, token_type_ids=np.zeros_like(ids))
        )[0][:, 0, :]
        return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-8)

    def query(self, q):
        return self.encode(["为这个句子生成表示以用于检索相关文章：" + q])[0]


if __name__ == "__main__":
    start = time.time()
    texts = [f"{r['name']} {r['section']} {r['text']}" for r in chunks()]
    print("chunks", len(texts), flush=True)
    (DATA / "bm25.json").write_text(
        json.dumps(bm25(texts), ensure_ascii=False, separators=(",", ":")), "utf8"
    )
    enc = Encoder()
    ids = sorted(range(len(texts)), key=lambda i: len(texts[i]))
    matrix = None
    for j in range(0, len(ids), 16):
        batch = ids[j : j + 16]
        vectors = enc.encode([texts[i] for i in batch])
        if matrix is None:
            matrix = np.zeros((len(texts), vectors.shape[1]), dtype=np.float32)
        matrix[batch] = vectors
        if j % 800 == 0:
            print(j, round(time.time() - start, 1), flush=True)
    np.save(DATA / "vectors.npy", matrix)
    print(matrix.shape, round(time.time() - start, 1), flush=True)

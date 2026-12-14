# 作业 4 · 模拟判案 API

用 3,520 份民事一审判决书训练一个判案服务。输入是新案在「本院认为」之前的案情，输出包含案由、适用法条、判决方向和判决主文。仅用于课程实验。

## 方法

1. [解析判决书](app/judge_api/fields.py)，从「本院认为」之后提取引用法条，从「判决如下」之后提取方向标签。预测时只读案情段。
2. [检索同类案件](app/judge_api/model.py)，优先识别明示案由，结合字级 TF-IDF、近邻投票与核岭回归，预测方向和法条。法条候选只取自训练文书。
3. [微调 Qwen](app/judge_api/qwen_train.py)，将案情压缩成诉请和争议焦点等摘要。在 Qwen2.5-0.5B-Instruct 最后一层的 `mlp.down_proj` 上训练秩为 8 的 LoRA 适配器，共 46,080 个可训练参数。模型从 A、B、C 中生成一个选项，依次表示支持、部分支持、驳回。最终方向分数由 Qwen 候选概率占 20%，检索与回归得分占 80%。
4. [生成主文](app/judge_api/verdict.py)，根据新案的当事人、诉请和金额选择裁判句式。部分赔偿金额取相似案例的赔付比例估算，复杂利息、共同责任、财产分割等仍可能预测不准。

## 留出验证

固定随机种子 70050，先用 3,168 件训练，留出 352 件与原文自动提取的标签比对，最终再用 3,520 件重训。[微调记录](微调记录.json) 包括模型版本、每轮损失与验证结果。

| 指标 | 结果 |
| --- | ---: |
| 四项非空 | 352 / 352 |
| 案由命中 | 351 / 352 |
| 仅用 Qwen，微调前 → 微调后方向命中 | 66 → 256 / 352 |
| 检索与回归方向命中 | 272 / 352 |
| 融合版方向命中 | 271 / 352 |
| 逐案法条集合 F1 均值 | 0.5366 |

微调提高了 Qwen 自身的方向命中率。融合版较单独使用检索与回归少命中 1 件。未单独评估主文准确率。以上为本地留出结果，独立于老师的测试。

## 在 Windows 上复现

需要 Python 3.11、PowerShell 和课程提供的 `judgments.jsonl`。在本文件所在的 `作业4` 目录中执行以下命令，模型和运行文件保存在已忽略的 `work/` 下。仓库不包含课件、判决书、模型权重或服务 Key。

### 1. 准备数据和运行环境

将课程数据解压后，把 `judgments.jsonl` 放入 `作业4\data\`，或将下方 `$data` 改为文件路径。

```powershell
$data = '.\data\judgments.jsonl'
py -3.11 -m venv .\work\venv
$python = '.\work\venv\Scripts\python.exe'
& $python -m pip install -r .\app\judge_api\requirements.txt
```

### 2. 下载基座模型并训练

使用 [Qwen 官方模型](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct) 的指定版本。脚本会检查权重文件的 SHA-256。训练过程只读取本地案情，在 CPU 上即可运行。

```powershell
$revision = '7ae557604adf67be50417f59c2c2f167def9a775'
$base = "https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct/resolve/$revision"
New-Item -ItemType Directory -Force -Path .\work\qwen | Out-Null
foreach ($file in 'config.json','tokenizer.json','tokenizer_config.json','LICENSE','model.safetensors') {
    curl.exe -fL --retry 2 "$base/$file" -o ".\work\qwen\$file"
    if ($LASTEXITCODE -ne 0) { throw "下载失败 $file" }
}
& $python .\app\judge_api\train.py $data .\work\model --validate
& $python .\app\judge_api\qwen_train.py $data .\work\model
```

### 3. 测试与提交

仅测试本机时，执行下列命令。测试脚本使用 10 件虚构案情，自动读取随机生成的作业 Key，不打印凭据。

```powershell
& $python .\app\judge_api\control.py start local
try {
    & $python .\app\judge_api\check.py --local
} finally {
    & $python .\app\judge_api\control.py stop
}
```

需要公网提交时，将 Windows 版 `cloudflared.exe` 复制为 `work\tunnel.exe`。已安装 cloudflared 的电脑可执行下列命令。

```powershell
Copy-Item -LiteralPath (Get-Command cloudflared.exe).Source -Destination .\work\tunnel.exe
```

双击 `app\启动并验证后复制.cmd`。公网验证通过后，把剪贴板里的地址、Key 和方法三行粘贴到作业提交框。保持联网和电脑唤醒，等批改结果出现后双击 `app\关闭判案服务.cmd`。重启隧道会更换地址和 Key，需要重新提交。请勿把提交内容写入 Git 仓库。

## 接口

服务只监听 `127.0.0.1:18084`，Cloudflare Quick Tunnel 只代理该服务。

| 接口 | 鉴权 | 返回 |
| --- | --- | --- |
| `GET /health` | 无 | HTTP 200 和 `{"ok":true}` |
| `POST /judge` | `Authorization: Bearer <作业 Key>` | JSON 对象，包含 `cause`、`laws`、`direction`、`verdict` |

请求体示例使用虚构案情。

```json
{"case_text":"原告甲某与被告乙某买卖合同纠纷一案。原告请求被告支付货款32000元，提交了送货单和结算清单。被告对金额无异议。"}
```

漏传或传错 Key 返回 HTTP 401。空案情返回 400。响应为一次性 JSON，不使用流式输出。

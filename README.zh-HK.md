# wyoming-audio8-tts

[![GitHub](https://img.shields.io/badge/GitHub-Wereling1992%2Fwyoming--audio8--tts-blue?logo=github)](https://github.com/Wereling1992/wyoming-audio8-tts)
[![Docker Pulls](https://img.shields.io/docker/pulls/wereling1992/wyoming-audio8-tts)](https://hub.docker.com/r/wereling1992/wyoming-audio8-tts)
[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)

為 **[Audio8-TTS-Realistic-Air](https://huggingface.co/Edge0/Audio8-TTS-Realistic-Air)** 而設嘅 Wyoming Protocol server，一個精簡嘅 0.6B zero-shot TTS 模型。

設計成可以輕鬆接入 **Home Assistant**。

**Docker Hub：** [wereling1992/wyoming-audio8-tts](https://hub.docker.com/r/wereling1992/wyoming-audio8-tts)

English documentation: [README.md](README.md).

## 功能

- Zero-shot 聲音克隆（放入清晰嘅參考 `.wav`，再將 `REFERENCE_TEXT` 設做逐字稿）
- 專為 **粵語（yue）** 優化
- **純 CPU：** 唔使 GPU
- 兼容 Wyoming Protocol（同 Home Assistant 開箱即用）
- 簡單嘅單一 voice 設計
- 首次運行會自動下載模型
- 用 SEED 可重現輸出（正整數會固定隨機種子）
- 精簡、非 root 嘅 image，內置 HEALTHCHECK（壓縮後 arm64 約 200 MB，amd64 約 236 MB）

## 快速開始

### Docker（推薦）

```bash
docker run -d \
  --name wyoming-audio8 \
  -p 10200:10200 \
  -v ./voices:/voices \
  -v a8-hf:/home/app/.cache/huggingface \
  -e REFERENCE_TEXT="<exact transcript of voices/reference.wav>" \
  wereling1992/wyoming-audio8-tts:latest
```

首次啟動會將模型（約 2.5 GB）下載到 cache volume，路徑係 `/home/app/.cache/huggingface`。之後啟動會重用；記住保持 volume 掛載住，否則重建 container 之後就要再下載一次。

擺一段清晰嘅粵語參考錄音做 `voices/reference.wav`（建議 5–15 秒），再將 `REFERENCE_TEXT` 設做佢嘅逐字稿。參考錄音會喺啟動時 encode 一次；如果你換咗個檔或者改咗 `REFERENCE_TEXT`，要重啟 container。

### Docker Compose

```bash
git clone https://github.com/Wereling1992/wyoming-audio8-tts.git
cd wyoming-audio8-tts
docker compose up -d --build
```

Compose 檔會喺本機 build image，掛載 `./voices` 同一個名為 `huggingface_cache` 嘅 volume 去 `/home/app/.cache/huggingface`，並設定 `SEED=0`。想開聲線克隆，啟動前要喺 `docker-compose.yml` 改好 `REFERENCE_TEXT`。

### 加入 Home Assistant

1. 去 **Settings → Devices & Services → Add Integration**
2. 搜尋 **Wyoming Protocol**
3. 輸入：
   - Host：行 container 嗰部機嘅 IP
   - Port：`10200`
4. 喺 **Settings → Voice assistants** 揀 audio8 / cantonese voice

## 環境變數

| 變數            | 預設值                        | 說明                                                  |
|-----------------|-------------------------------|-------------------------------------------------------|
| MODEL_ID        | Edge0/Audio8-TTS-Realistic-Air | Hugging Face 模型 ID                                  |
| LANGUAGE        | yue                           | 語言代碼（`yue` = 粵語）                               |
| VOICE_NAME      | cantonese                     | 喺 HA 顯示嘅 voice 名稱                               |
| REFERENCE_AUDIO | /voices/reference.wav         | 參考錄音嘅路徑                                        |
| REFERENCE_TEXT  | *（空）*                      | 參考錄音嘅逐字稿。要做 cloning 就必填；如果留空，server 會出 warning 並以唔 clone 嘅模式運行 |
| DEVICE          | cpu                           | 固定用 CPU                                            |
| URI             | tcp://0.0.0.0:10200           | Wyoming server 監聽地址                               |
| SEED            | 0                             | 0、空或者負數 = 每次請求隨機；正整數 = 固定 seed（同一部機、同一個 torch 版本） |

以上設定亦可以用 CLI flag 傳入（`--uri`、`--model-id`、`--language`、`--voice-name`、`--reference-audio`、`--reference-text`、`--device`、`--seed`）。`--version` 會印出目前版本（`0.1.2`）然後結束；`--debug` 會開啟詳細 log。`--seed` 嘅規則同 `SEED` 一樣；如果唔係整數，啟動時會被拒收。

## 備註

- **純 CPU 而且慢：** 喺 Apple M1 用粵語句子實測，native 平均 RTF 約 4.9（1–8 條 thread 之間 4.65–4.95；獨立重跑 4.93），Docker 入面約 19（0.1.1 係 18.6；0.1.2 重新 build 後 18.93；獨立重跑 19.6）。RTF 意思係每產生一秒音訊要幾多秒運算。一句約 3 秒嘅語音，native 要等約 14 秒，container 要等約 60–80 秒。首音延遲 native 約 14–22 秒、container 約 60–80 秒，視乎暖機狀態。加 CPU thread 冇幫助；瓶頸係序列長度同記憶體頻寬。container 比 native 慢約 4 倍，係 Docker Desktop Linux VM 常見嘅損耗，唔係 pipeline bug。
- **記憶體：** 各次測試 peak RSS 約 5.2–5.4 GB（0.1.2 重新 build 實測 5379 MB；獨立重跑 4.7 GB）。請用最少 8 GB RAM 嘅機；4 GB 嘅機好可能會記憶體不足。
- **克隆要齊兩樣：** 要提供清晰嘅參考錄音 **同埋** 佢嘅逐字稿（經 `REFERENCE_TEXT`）。如果 `REFERENCE_TEXT` 留空（或者搵唔到 `REFERENCE_AUDIO`），server 會出 warning，並以唔 clone 嘅模式運行。
- 用一段清晰嘅 5–15 秒錄音，單一講者，冇背景音樂或者雜音。
- **Reference 快取：** 參考錄音會喺 server 啟動時 encode 一次。換咗 `voices/reference.wav` 或者改咗 `REFERENCE_TEXT` 之後，要重啟 container。
- **Seed：** `SEED=0`（預設；留空或者負數效果一樣）會令每次請求產生隨機音訊；正整數會固定 seed（`SEED=1234`／`--seed 1234`），同一部機、同一個 torch 版本之下，同一段文字會出同一段音訊。唔保證跨機或者跨版本逐 byte 一樣。非整數值會喺啟動時被拒收。
- **版本：** `0.1.2`，會由 `--version` 同 Wyoming `Info` 回應報出。
- **Container：** runtime 以非 root 用戶 `app`（uid 1000）運行；模型 cache 喺 `/home/app/.cache/huggingface`。內置 `HEALTHCHECK` 會喺 600 秒 start period 之後，每 30 秒連接 TCP port 10200（5 秒 timeout，重試 3 次）；佢只係檢查個 port 收唔收到連線，唔會測試合成得唔得。壓縮後 image 約 200 MB（linux/arm64）／約 236 MB（linux/amd64），用 `docker save | gzip -6` 量度。個 image 係 runtime-only：已經移除 pip 同 setuptools，所以唔支援喺 container 入面裝額外 package 或者編譯 extension。

## 授權

- 本專案：Apache-2.0
- 底層模型：Apache-2.0

## 鳴謝

- 模型：[Audio8-TTS-Realistic-Air](https://huggingface.co/Edge0/Audio8-TTS-Realistic-Air)（Edge0 開發）
- Wyoming Protocol：[OHF-Voice/wyoming](https://github.com/OHF-Voice/wyoming)

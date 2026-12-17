# wyoming-audio8-tts

本地 Home Assistant 文字轉語音（TTS），採用精簡嘅 0.6B **[Audio8-TTS-Realistic-Air](https://huggingface.co/Edge0/Audio8-TTS-Realistic-Air)** 模型，支援 zero-shot 聲音克隆，專為粵語調校。佢只喺 CPU 上以 Wyoming protocol 提供服務，所以 Home Assistant 會當佢係本地 TTS provider。

[![CI](https://github.com/Wereling1992/wyoming-audio8-tts/actions/workflows/ci.yml/badge.svg)](https://github.com/Wereling1992/wyoming-audio8-tts/actions/workflows/ci.yml)
[![Docker Pulls](https://img.shields.io/docker/pulls/wereling1992/wyoming-audio8-tts)](https://hub.docker.com/r/wereling1992/wyoming-audio8-tts)
[![License](https://img.shields.io/github/license/Wereling1992/wyoming-audio8-tts.svg)](LICENSE)

- **資料來源：** 模型權重嚟自 Hugging Face 上嘅 [Edge0/Audio8-TTS-Realistic-Air](https://huggingface.co/Edge0/Audio8-TTS-Realistic-Air)，首次啟動時下載（約 2.5 GB）到 cache volume
- **配合使用：** Home Assistant 內置嘅 [Wyoming Protocol](https://www.home-assistant.io/integrations/wyoming/) 整合，唔使 HACS

English documentation: [README.md](README.md).

## 功能

- **聲音克隆：** 用一段清晰嘅參考 `.wav` 加埋 `REFERENCE_TEXT` 入面嘅逐字稿，就可以做 zero-shot 聲音克隆。
- **粵語：** 專為粵語（`yue`）優化。
- **純 CPU：** 唔使 GPU；用 CPU-only PyTorch wheel。
- **Home Assistant 即用：** 講 Wyoming Protocol，Home Assistant 內置整合會自動搵到佢。
- **單一 voice：** 簡單嘅單一 voice 設計；喺 Home Assistant 顯示嘅名稱由 `VOICE_NAME` 設定（預設 `cantonese`）。
- **自動下載模型：** 首次啟動會下載模型（約 2.5 GB）到 cache volume；之後啟動會重用。
- **可重現輸出：** 正數 `SEED` 會固定隨機種子，同一部機、同一個 torch 版本之下，同一段文字會出同一段音訊。
- **Reference 聲音快取：** 參考錄音會喺啟動時 encode 一次，每句大約省 0.9 秒運算。
- **精簡、加固嘅 image：** 壓縮後約 200 MB（linux/arm64）／236 MB（linux/amd64）；以非 root 用戶 `app`（uid 1000）運行、內置 `HEALTHCHECK`，而且係 runtime-only（入面冇 `pip` 同 `setuptools`）。

## 安裝

### Docker（推薦）

1. 確保行 TTS server 嗰部機已經裝好 Docker 而且開咗。
2. 擺一段清晰嘅粵語參考錄音喺 `voices/reference.wav`（建議 5–15 秒、單一講者、冇背景音樂或者雜音），再用佢嘅逐字稿啟動 container：

   ```bash
   docker run -d \
     --name wyoming-audio8 \
     -p 10200:10200 \
     --restart unless-stopped \
     -v ./voices:/voices \
     -v a8-hf:/home/app/.cache/huggingface \
     -e REFERENCE_TEXT="<exact transcript of voices/reference.wav>" \
     wereling1992/wyoming-audio8-tts:latest
   ```

3. 打開 Home Assistant，去 **Settings → Devices & Services**。
4. 撳 **Add Integration**，搜尋 **Wyoming Protocol**。
5. 輸入行 Docker 嗰部機嘅 LAN IP 地址同 port `10200`。
6. 去 **Settings → Voice Assistants → Text-to-Speech**，揀 program `audio8`、voice `cantonese`。

首次啟動會將模型（約 2.5 GB）下載到 cache volume，路徑係 `/home/app/.cache/huggingface`。之後啟動會重用；記住保持 volume 掛載住，否則重建 container 之後就要再下載模型。

參考錄音會喺啟動時 encode 一次。如果你換咗 `voices/reference.wav` 或者改咗 `REFERENCE_TEXT`，要重啟 container。如果兩樣都唔齊，server 會出 warning 並以唔 clone 嘅模式運行。

Container 以非 root 用戶 `app`（uid 1000）運行。內置 `HEALTHCHECK` 會喺 600 秒 start period 之後，每 30 秒連接 TCP port 10200（5 秒 timeout，重試 3 次）；佢只係檢查個 port 收唔收到連線，唔會測試合成得唔得。個 image 係 runtime-only：已經移除 `pip` 同 `setuptools`，所以唔支援喺 container 入面裝額外 package 或者編譯 extension。

### Docker Compose

`docker-compose.yml` 喺 repo 入面係一份可以直接用嘅範例，會喺本機 build image（`docker compose up -d --build`）。下面範例就用已發佈嘅 image：

```yaml
services:
  wyoming-audio8:
    image: wereling1992/wyoming-audio8-tts:latest
    container_name: wyoming-audio8
    restart: unless-stopped
    ports:
      - "10200:10200"
    volumes:
      - ./voices:/voices
      - huggingface_cache:/home/app/.cache/huggingface
    environment:
      - MODEL_ID=Edge0/Audio8-TTS-Realistic-Air
      - LANGUAGE=yue
      - VOICE_NAME=cantonese
      - REFERENCE_AUDIO=/voices/reference.wav
      # voices/reference.wav 嘅完整逐字稿；做 cloning 就必填
      - REFERENCE_TEXT=
      - DEVICE=cpu
      - URI=tcp://0.0.0.0:10200
      # 0 = 每次請求隨機；正整數 = 固定 seed
      - SEED=0

volumes:
  huggingface_cache:
```

用 `docker compose up -d` 運行；想開 cloning，啟動前要喺 compose 檔改好 `REFERENCE_TEXT`，之後跟返上面 steps 3–6 加入 Home Assistant。

## 設定

所有設定都係環境變數，所以唔使 config 檔。

| 變數 | 預設值 | 說明 |
|---|---|---|
| `MODEL_ID` | `Edge0/Audio8-TTS-Realistic-Air` | Hugging Face 模型 ID |
| `LANGUAGE` | `yue` | 語言代碼（`yue` = 粵語） |
| `VOICE_NAME` | `cantonese` | 喺 Home Assistant 顯示嘅 voice 名稱 |
| `REFERENCE_AUDIO` | `/voices/reference.wav` | 參考錄音嘅路徑 |
| `REFERENCE_TEXT` | （空） | 參考錄音嘅完整逐字稿。要做 cloning 就必填；如果留空（或者搵唔到 `REFERENCE_AUDIO`），server 會出 warning 並以唔 clone 嘅模式運行。 |
| `DEVICE` | `cpu` | Torch device；CPU-only build，照留 `cpu` 就得 |
| `URI` | `tcp://0.0.0.0:10200` | Wyoming server 監聽地址（`tcp://` 或 `unix://`） |
| `SEED` | `0` | `0`、空或者負數 = 每次請求隨機；正整數 = 固定 seed，同一部機、同一個 torch 版本之下可重現音訊 |

以上設定亦可以用 CLI flag 傳入（`--uri`、`--model-id`、`--language`、`--voice-name`、`--reference-audio`、`--reference-text`、`--device`、`--seed`）。`--version` 會印出目前版本（`0.1.2`）然後結束；`--debug` 會開啟詳細 log。`--seed` 或者 `SEED` 如果唔係整數，啟動時會被拒收。

## 聲音與音訊

- **單一 voice：** server 只提供一把 voice，預設顯示做 `cantonese`（`VOICE_NAME`），屬於 program `audio8`，語言係 `yue`（`LANGUAGE`）。
- **聲音克隆：** zero-shot cloning 需要一段清晰嘅 5–15 秒錄音放喺 `voices/reference.wav`（單一講者、冇背景音樂或者雜音），再將佢嘅完整逐字稿放入 `REFERENCE_TEXT`。如果兩樣都唔齊，server 會出 warning 並以唔 clone 嘅模式運行。
- **Reference 快取：** 參考錄音會喺 server 啟動時 encode 一次並 cache 住；換咗 `voices/reference.wav` 或者改咗 `REFERENCE_TEXT` 就要重啟 container。喺 M1 上面，每句大約省 0.85–0.98 秒（8–9%）。
- **音訊格式：** 44.1 kHz（跟模型設定），單聲道，16-bit PCM，每 chunk 約 250 ms。成句會合成完先開始出聲，所以首音延遲等於成句合成時間。
- **速度：** 喺 Apple M1 用粵語句子實測，native 平均 RTF 約 4.9（1–8 條 thread 之間 4.65–4.95；獨立重跑 4.93），Docker 入面約 19（0.1.1 係 18.6；0.1.2 重新 build 後 18.93；獨立重跑 19.6）。RTF 意思係每產生一秒音訊要幾多秒運算。一句約 3 秒嘅語音，native 要等約 14 秒，container 要等約 60–80 秒；首音延遲 native 約 14–22 秒、container 約 60–80 秒，視乎暖機狀態。加 CPU thread 冇幫助；瓶頸係序列長度同記憶體頻寬。container 比 native 慢約 4 倍，係 Docker Desktop Linux VM 常見嘅損耗，唔係 pipeline bug。
- **記憶體：** 各次測試 peak RSS 約 5.2–5.4 GB（0.1.2 重新 build 實測 5379 MB；獨立重跑 4.7 GB）。請用最少 8 GB RAM 嘅機；4 GB 嘅機好可能會記憶體不足。
- **Seed：** `SEED=0`（預設；留空或者負數效果一樣）會令每次請求產生隨機音訊；正整數會固定 seed（`SEED=1234`／`--seed 1234`），同一部機、同一個 torch 版本之下，同一段文字會出同一段音訊。唔保證跨機或者跨版本逐 byte 一樣。非整數值會喺啟動時被拒收。

## 自動化範例

每朝 8 點報時（entity ID 請換做你自己嘅）：

```yaml
automation:
  - alias: "Morning announcement"
    trigger:
      - platform: time
        at: "08:00:00"
    action:
      - service: tts.speak
        target:
          entity_id: tts.audio8
        data:
          media_player_entity_id: media_player.living_room
          message: "早晨，而家係八點鐘。"
```

## 故障排除

- **Home Assistant 連唔到 server：** 要用 Docker host 嘅 LAN IP，唔好用 `localhost`。喺 Home Assistant 入面，`localhost` 指 Home Assistant 自己，唔係 container host。
- **Text-to-Speech 冇 `audio8` program：** 等首次下載模型（約 2.5 GB）完成（`docker logs -f wyoming-audio8`），然後 reload Wyoming integration 同 voice assistants；重啟 Home Assistant 都可以。
- **Cloning 冇生效：** 睇 log 有冇 `Reference audio not found` 或者 `REFERENCE_TEXT is empty`。`voices/reference.wav` 同 `REFERENCE_TEXT` 兩樣都要有；冇嘅話 server 會出 warning 並以唔 clone 嘅模式運行。
- **換咗參考錄音但係把聲冇變：** 參考錄音會喺啟動時 encode 一次；改咗 `voices/reference.wav` 或者 `REFERENCE_TEXT` 之後要重啟 container。
- **每次重建 container 都要重新下載模型：** 掛載一個 volume 去 `/home/app/.cache/huggingface`，好似上面 Docker 指令咁。
- **第一次回覆好慢：** 呢個係 CPU-only 0.6B 模型。實測 RTF native 約 4.9、Docker 約 19；加 CPU thread 冇幫助。一句約 3 秒嘅句子，native 要等約 14 秒，container 要等 60–80 秒。
- **Container 被殺或者記憶體不足：** peak RSS 約 5.2–5.4 GB；請用最少 8 GB RAM 嘅機。
- **Container 首次啟動一直停喺 `starting`：** 首次啟動要下載約 2.5 GB，healthcheck 容許 600 秒 start period；用 `docker logs -f wyoming-audio8` 睇進度。
- **Container 變 unhealthy：** healthcheck 只係測試 TCP port 10200 收唔收到連線；檢查 log 同 port mapping（`-p 10200:10200`）。
- **Container 入面裝唔到 package 或者編譯 extension：** 個 image 係 runtime-only（已移除 `pip` 同 `setuptools`）；要裝額外工具就喺 host 裝，或者自己 build 一個 derived image。
- **同一個 seed 出唔同音訊：** `SEED` 只保證同一部機、同一個 torch 版本嘅輸出一樣；跨機或者跨版本可以唔同。
- **Clone 質素麻麻：** 用一段清晰嘅 5–15 秒單一講者錄音，冇背景音樂或者雜音，並提供佢嘅完整逐字稿。
- **睇 log 同 health：** `docker logs -f wyoming-audio8`；`docker inspect --format '{{.State.Health.Status}}' wyoming-audio8`。

## 由原始碼建置

需要 Python 3.11。模型（約 2.5 GB）會喺首次啟動時由 Hugging Face 下載到 Hugging Face cache（`HF_HOME`；Docker 入面係 `/home/app/.cache/huggingface`）。

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m wyoming_audio8 \
  --uri tcp://0.0.0.0:10200 \
  --reference-audio /path/to/reference.wav \
  --reference-text "逐字稿"
```

喺 Linux，先裝 CPU-only PyTorch wheel，避免 pip 拉埋 CUDA library：

```bash
pip install --index-url https://download.pytorch.org/whl/cpu torch==2.15.0 torchaudio==2.11.0
```

自己 build Docker image：

```bash
docker build -t wereling1992/wyoming-audio8-tts:latest .
```

多架構 build：

```bash
docker buildx build --platform linux/amd64,linux/arm64 \
  -t wereling1992/wyoming-audio8-tts:latest --push .
```

## 開發

每次 push 同 pull request，CI 都會跑同一套檢查：

```bash
pip install -e ".[dev]" -r requirements.txt
ruff format --check .
ruff check .
pytest -q -m "not slow"
```

Repo 一共有 24 個測試：21 個快速測試唔使模型都跑得，另外 3 個 slow integration test 需要真模型同參考錄音：

```bash
REFERENCE_AUDIO=/path/to/reference.wav REFERENCE_TEXT="逐字稿" pytest -q -m slow
```

Image 會發佈到 `linux/amd64` 同 `linux/arm64`。Repo 亦都附有 `DOCKERHUB.md`，係 Docker Hub 頁面用嘅版本。

## 授權

- 本專案：Apache-2.0。詳見 [LICENSE](LICENSE)。
- 底層模型：Apache-2.0。

## 鳴謝

- 模型：[Audio8-TTS-Realistic-Air](https://huggingface.co/Edge0/Audio8-TTS-Realistic-Air)（Edge0 開發）
- Wyoming Protocol：[OHF-Voice/wyoming](https://github.com/OHF-Voice/wyoming)

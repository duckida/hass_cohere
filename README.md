<img src="assets/icon.svg" width="64" height="64" alt="">

# Cohere Speech-to-Text for Home Assistant

A custom Home Assistant integration that connects [Cohere Transcribe 2](https://docs.cohere.com/docs/transcribe)
to the **Assist Pipeline** as a speech-to-text engine. Speak to Assist and Cohere turns your audio into text; your
existing conversation agent and text-to-speech engine handle the rest.

## Free tier check

Yes — Cohere has a free tier that works for this integration (verified against Cohere's documentation before building):

| Item | Free trial key limit |
| --- | --- |
| Price | **Free** |
| Audio Transcriptions API | **1,000 requests / month** |
| Audio Transcriptions rate limit | **20 requests / minute** |
| Maximum audio file size | **25 MB** |
| Models | Cohere Transcribe 2 and Transcribe 2 Nano |

Sources: [Rate limits and API key types](https://docs.cohere.com/docs/rate-limits) and
[Cohere Transcribe availability](https://docs.cohere.com/docs/transcribe).

Create a free trial key at <https://dashboard.cohere.com/api-keys>. Cohere may change its free-tier limits, so check
the rate-limits page before relying on it for high-volume use.

## Features

- Works as an Assist Pipeline **speech-to-text** engine (Settings → Voice assistants → Assist).
- Uses Cohere's `POST /v2/audio/transcriptions` (`multipart/form-data`) endpoint.
- Supports **Cohere Transcribe 2** (`cohere-transcribe-2.0`) and **Transcribe 2 Nano** (`cohere-transcribe-2.0-nano`).
- Supports all 14 Transcribe 2 languages: Arabic, Chinese (Mandarin), Dutch, English, French, German, Greek,
  Italian, Japanese, Korean, Polish, Portuguese, Spanish, and Vietnamese.
- **Auto language detection** (send `language=auto`) or use the language selected in the Assist pipeline.
- **Clean** transcripts (removes filler words and repetitions, the default for voice commands) or **verbatim**
  transcripts.
- UI config flow with API key validation, re-authentication, and an options flow. No YAML required.
- Validates your API key with `GET /v1/models`, so setup does not consume an audio transcription request.

## Audio support

The integration advertises the format used by Assist voice satellites (ESPHome, Home Assistant Voice, etc.):

- Container: **WAV**
- Codec: **PCM**
- Bit rate: **16-bit**
- Sample rate: **16 kHz**
- Channels: **mono**

Audio is buffered for the duration of the spoken command and uploaded as one file because Cohere's transcription API
is a file-upload endpoint, not a streaming WebSocket. Commands are limited to 25 MB by Cohere; normal Assist commands
are far below that.

## Installation

### HACS (recommended)

1. Open **HACS** in Home Assistant.
2. Open the three-dot menu → **Custom repositories**.
3. Add `https://github.com/duckida/hass_cohere` as an **Integration**.
4. Find **Cohere Speech-to-Text** in HACS and install it.
5. Restart Home Assistant.

### Manual installation

Copy `custom_components/cohere_stt` from this repository into your Home Assistant configuration directory:

```text
/config/custom_components/cohere_stt/
```

Restart Home Assistant.

## Configuration

1. Go to **Settings → Devices & services → Add integration**.
2. Search for **Cohere Speech-to-Text**.
3. Create a free trial API key at <https://dashboard.cohere.com/api-keys> and paste it into the form.
4. Choose:
   - **Transcription model**: `Cohere Transcribe 2` (most accurate) or `Cohere Transcribe 2 Nano` (smaller/faster).
   - **Language handling**: `Auto-detect language` (recommended) or `Use Assist pipeline language`.
   - **Transcript style**: `Clean` (recommended for Assist) or `Verbatim`.
5. Submit. The integration validates the key and creates one **Speech-to-text** entity.

You can change the model, language handling, and transcript style later from the integration's **Configure** button.

## Use it in the Assist Pipeline

1. Go to **Settings → Voice assistants**.
2. Create a new assistant or select your existing one.
3. Under **Speech-to-text**, choose **Cohere Speech-to-text** (the entity created by this integration).
4. Keep your preferred **Conversation agent** and **Text-to-speech** engine.
5. Save and test with Assist or your voice satellite.

If you use a language in the pipeline that Cohere does not support, assign a pipeline using one of the supported
languages above. With auto-detect enabled, the pipeline language is only used to filter available engines; Cohere
detects the spoken language for each request.

## Troubleshooting

| Symptom | Cause / fix |
| --- | --- |
| "Cohere rejected this API key" during setup | Copy the full key from the Cohere dashboard. Do not use a key ID. If the key was rotated, re-authenticate from the integration entry. |
| "Cohere rate limit reached" | Trial keys allow 20 requests/minute and 1,000 audio requests/month. Wait a minute, or check your monthly usage in the Cohere dashboard. |
| Transcription returns an error in Assist | Check the Home Assistant logs for `cohere_stt`. The audio must be WAV/PCM/16-bit/16 kHz/mono (the normal Assist satellite format). |
| Integration asks to re-authenticate | Cohere rejected the saved key (for example, it was revoked or replaced). Follow the re-authentication prompt. |

## Privacy

Audio from your Assist pipeline is sent to Cohere's API (`https://api.cohere.com`) for transcription. The API key is
stored in Home Assistant's config entry storage and is only sent to Cohere in the `Authorization` header.

## Development

The repository contains tests using `pytest-homeassistant-custom-component`:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements_test.txt
.venv/bin/pytest
```

## License

[MIT](LICENSE)

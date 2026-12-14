# Avisos de terceros

Este proyecto se distribuye bajo la licencia MIT (ver [`LICENSE`](LICENSE)) y usa software de
terceros, cada uno con su propia licencia. Esta lista es informativa: sale de los metadatos de cada
paquete (`pip-licenses`, 22/11/2026, versiones de [`requirements.lock.txt`](requirements.lock.txt)) y
puede contener errores. La licencia que vale es la del propio paquete.

Las dependencias de Python **no se incluyen en este repositorio**: se instalan con `pip`. Sus
licencias solo obligan de forma directa cuando se reparte un programa que las contiene (el futuro .exe,
ver `ROADMAP.md`, sección 5).

## Dependencias de Python

**Permisivas (MIT, BSD, PSF, Unlicense, MIT-0, MIT-CMU y similares):** ImageIO, Jinja2, MarkupSafe,
PyYAML, aiohappyeyeballs, anyio, attrs, cffi, charset-normalizer, click, colorama, ctranslate2,
decorator, faster-whisper, filelock, fsspec, future, h11, httpcore2, httplib2, httpx2, idna,
imageio-ffmpeg (el paquete; ver el apartado de FFmpeg), more-itertools, moviepy, mpmath, networkx, numba,
numpy, oauthlib, onnxruntime, openai-whisper, pillow, proglog, protobuf, pyasn1, pyasn1_modules,
pycparser, pyparsing, python-dotenv, requests-oauthlib, sympy, tabulate, tiktoken, truststore,
typing_extensions, urllib3, yt-dlp (Unlicense).

**BSD-3-Clause, con bibliotecas GPL incluidas:** `av` (PyAV 15.1.0). El código de PyAV es BSD-3-Clause,
pero la wheel instalada incluye en `av.libs` bibliotecas como libx264 y libx265 (GPL).

**Apache-2.0 (o doble licencia con Apache-2.0):** aiohttp, aiosignal, cryptography, flatbuffers,
frozenlist, google-api-core, google-api-python-client, google-auth, google-auth-httplib2,
google-auth-oauthlib, googleapis-common-protos, hf-xet, huggingface_hub, llvmlite, multidict, packaging,
propcache, proto-plus, regex (Apache-2.0 y CNRI-Python), requests, tokenizers, torch (varias licencias
permisivas), uritemplate, yarl.

**MPL-2.0:** certifi, tqdm (MPL-2.0 y MIT).

**MIT:** edge-tts.

## Pendiente de comprobar antes de repartir un .exe

- **FFmpeg.** `imageio-ffmpeg` incluye un ejecutable de ffmpeg cuya licencia no es la del paquete
  (BSD) sino la de la compilación concreta (las que llevan x264 son GPL). Hay que comprobarla, incluir su
  aviso y ofrecer el enlace a su código fuente.
- **`av` (PyAV).** `faster-whisper` depende de él. No redistribuir su wheel actual dentro de un
  ejecutable cerrado sin resolver antes la licencia de libx264 y libx265.
- **Modelos de Whisper.** Los pesos descargados por `faster-whisper` tienen su propia licencia: revisarla
  al decidir si se incluyen en el paquete.
- **Fuente de las etiquetas.** Impact (de Windows) no se puede redistribuir; hay que incluir una fuente
  libre.
- **Servicios externos.** `edge-tts` y `yt-dlp` usan servicios de Microsoft y YouTube cuyas condiciones de
  uso son independientes de estas licencias.


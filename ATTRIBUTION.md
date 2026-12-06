# Attribution

ReceiptForge is an original application. It is not a fork and contains no copied code from Dext or any other receipt product.

## Runtime dependencies

| Component | License | Use |
| --- | --- | --- |
| FastAPI | MIT | HTTP API |
| Starlette | BSD-3-Clause | ASGI foundations |
| Uvicorn | BSD-3-Clause | ASGI server |
| SQLAlchemy | MIT | ORM and database access |
| psycopg (psycopg 3) | LGPL-3.0-or-later | PostgreSQL driver |
| PostgreSQL | PostgreSQL License | Database |
| Pydantic / pydantic-settings | MIT | Validation and configuration |
| python-multipart | Apache-2.0 | Multipart uploads |
| PyMuPDF | AGPL-3.0-or-later | PDF text extraction and page rendering |
| Tesseract OCR | Apache-2.0 | Default local OCR engine |
| PaddleOCR | Apache-2.0 | Optional local OCR engine |
| PaddlePaddle | Apache-2.0 | Optional PaddleOCR runtime |
| Docling | MIT | Optional layout/table extraction |
| Ollama | MIT | Optional local LLM runtime |
| httpx | BSD-3-Clause | Ollama HTTP client |
| React / React DOM | MIT | Web UI |
| React Router | MIT | Client routing |
| Vite | MIT | Frontend build |
| TypeScript | Apache-2.0 | Frontend type checking |
| nginx | BSD-2-Clause | Static file serving and reverse proxy |
| Docker / Compose | Apache-2.0 | Packaging |

## Model weights

PaddleOCR and Docling download model weights at runtime when first used. Those weights may carry their own licenses and usage terms; review them before redistribution or commercial deployment. Ollama models are downloaded separately by the operator and are not bundled.

## License compatibility note

PyMuPDF is licensed under AGPL-3.0-or-later (or a commercial license). ReceiptForge is itself AGPL-3.0-or-later, so this dependency is compatible. If you reuse this code under a different license, replace PyMuPDF or obtain an appropriate commercial license.

The full AGPL-3.0 text is in [LICENSE](LICENSE).

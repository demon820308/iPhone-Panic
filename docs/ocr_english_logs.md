# OCR English Log Notes

This project targets English panic logs, and the backend now uses PaddleOCR only.

## Default OCR setup

- `IPANIC_PADDLE_OCR_LANG=en`
- Install `paddleocr` and `paddlepaddle`

## Start commands

```powershell
python -m pip install paddleocr paddlepaddle
python -m uvicorn server.main:app --reload --port 8000
```

## Behavior

- `server/services/ocr_service.py` calls `PaddleOCR(lang="en")`
- If OCR dependencies are missing, the API returns an explicit OCR error
- The image upload endpoint feeds the extracted text into the diagnosis engine

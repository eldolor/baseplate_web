#!/bin/bash
export PYTHONUNBUFFERED=1
exec streamlit run app.py \
  --server.port=8501 \
  --server.address=0.0.0.0 \
  --server.headless=true \
  --logger.level=warning \
  --client.toolbarMode=minimal \
  --client.showErrorDetails=true

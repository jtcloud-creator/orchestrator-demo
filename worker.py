#!/usr/bin/env python3
import os
import json
import logging
from fastapi import FastAPI, Request
import uvicorn
from groq import Groq

log = logging.getLogger("worker")
app = FastAPI()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
client = Groq(api_key=GROQ_API_KEY)

@app.post("/task")
async def handle_task(payload: dict):
    issue_id = payload.get("issue_id")
    title = payload.get("title")
    body = payload.get("body")
    # 简单示例：用 groq 生成代码摘要
    try:
        resp = client.chat.completions.create(
            model="mixtral-8x7b-32768",
            messages=[{"role": "user", "content": f"Summarize the issue:\n{title}\n{body}"}],
            temperature=0.5,
        )
        summary = resp.choices[0].message.content.strip()
    except Exception as e:
        log.error("groq error: %s", e)
        return {"status": "error", "reason": str(e)}
    # 这里可以把结果推回 GitHub（示例省略）
    log.info("Issue %s processed: %s", issue_id, summary)
    return {"status": "ok", "summary": summary}

if __name__ == "__main__":
    port = int(os.getenv("PORT", 8001))
    uvicorn.run(app, host="0.0.0.0", port=port)

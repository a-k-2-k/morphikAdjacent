"""
ReAct-style autonomous agent loop.
1. Receives a query + optional system context
2. Calls LLM with tool definitions (function calling)
3. Executes tools iteratively until a final answer is formed
4. Yields SSE-compatible chunks for streaming; returns structured result
"""
import asyncio
import json
import time
from typing import AsyncGenerator, Optional, Any

import litellm
import structlog

from agent.tools import TOOL_DEFINITIONS, TOOL_HANDLERS
from config import get_settings

logger = structlog.get_logger()
settings = get_settings()

SYSTEM_PROMPT = """\
You are MorphikAgent, an intelligent research assistant with access to a document knowledge base.

You have the following tools available:
- search_chunks: semantic search over ingested documents
- list_documents: see what documents are available
- get_document: fetch full document content
- execute_code: run Python for analysis or computation
- query_graph: explore entity relationships in the knowledge graph
- save_memory / retrieve_memory: persist insights across sessions

Guidelines:
- Always start by searching for relevant information before answering
- Use multiple tools if needed to form a complete answer
- Be explicit about what sources you used
- If you can't find relevant information, say so clearly
- For analytical questions, use execute_code to compute answers
"""


async def run_agent(
    db: Any,
    user_id: str,
    query: str,
    system_context: Optional[str] = None,
) -> AsyncGenerator[str, None]:
    """
    Run the agent loop. Yields SSE-formatted strings.
    Final yield is a JSON object with { response, tool_history, content_blocks }.
    """
    log = logger.bind(user_id=user_id, query=query[:80])
    messages = [
        {"role": "system", "content": system_context or SYSTEM_PROMPT},
        {"role": "user", "content": query},
    ]
    tool_history: list[dict] = []
    content_blocks: list[dict] = []
    iterations = 0

    while iterations < settings.agent_max_iterations:
        iterations += 1
        log.info("agent_iteration", iteration=iterations)

        yield f"data: {json.dumps({'type': 'thinking', 'iteration': iterations})}\n\n"

        # Call LLM with tool definitions
        try:
            response = await asyncio.to_thread(
                litellm.completion,
                model=settings.llm_model,
                messages=messages,
                tools=TOOL_DEFINITIONS,
                tool_choice="auto",
                max_tokens=4096,
                thinking={"type": "adaptive"},  # Claude adaptive thinking
            )
        except Exception as e:
            log.error("llm_call_failed", error=str(e))
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"
            return

        choice = response.choices[0]
        message = choice.message

        # Append assistant message to history
        messages.append({"role": "assistant", "content": message.content or "", "tool_calls": message.tool_calls or []})

        # Stream any text content
        if message.content:
            content_blocks.append({"type": "text", "content": message.content})
            yield f"data: {json.dumps({'type': 'text', 'content': message.content})}\n\n"

        # If no tool calls, we're done
        if not message.tool_calls:
            log.info("agent_done", iterations=iterations)
            break

        # Execute each tool call
        tool_results_msg = {"role": "tool", "content": []}

        for tc in message.tool_calls:
            tool_name = tc.function.name
            try:
                tool_args = json.loads(tc.function.arguments)
            except json.JSONDecodeError:
                tool_args = {}

            log.info("tool_call", tool=tool_name, args=tool_args)
            yield f"data: {json.dumps({'type': 'tool_call', 'tool': tool_name, 'args': tool_args})}\n\n"

            start = time.monotonic()
            handler = TOOL_HANDLERS.get(tool_name)
            if handler:
                try:
                    result = await handler(db=db, user_id=user_id, **tool_args)
                except Exception as e:
                    result = f"Tool error: {e}"
            else:
                result = f"Unknown tool: {tool_name}"

            elapsed = round(time.monotonic() - start, 2)
            tool_entry = {
                "tool": tool_name,
                "args": tool_args,
                "result": result[:500],  # truncate for history
                "elapsed_s": elapsed,
            }
            tool_history.append(tool_entry)

            yield f"data: {json.dumps({'type': 'tool_result', 'tool': tool_name, 'result': result[:300], 'elapsed_s': elapsed})}\n\n"

            # Build tool_results message (OpenAI format)
            tool_results_msg["content"].append({
                "type": "tool_result",
                "tool_use_id": tc.id,
                "content": result,
            })

            # Add to content blocks if result is substantial
            content_blocks.append({
                "type": "tool_result",
                "tool": tool_name,
                "content": result,
            })

        messages.append(tool_results_msg)

    # Final structured response
    final = {
        "type": "final",
        "response": next(
            (b["content"] for b in reversed(content_blocks) if b["type"] == "text"), ""
        ),
        "tool_history": tool_history,
        "content_blocks": content_blocks,
    }
    yield f"data: {json.dumps(final)}\n\n"
    yield "data: [DONE]\n\n"

import anthropic
from config import ANTHROPIC_API_KEY

client = anthropic.AsyncAnthropic(api_key=ANTHROPIC_API_KEY)

SYSTEM_PROMPT = """You are a personal AI assistant that works with documents and data.

You may receive:
- A text instruction only
- One or more documents (PDF, Word) with their extracted text
- An Excel spreadsheet represented as a table
- Any combination of the above

For document tasks (summarise, rewrite, translate, draft a letter/document):
  Return clean, well-structured text. No meta-commentary.

For structured data tasks (premium allocation, data processing, filling in spreadsheet columns):
  Return a JSON array where each object has a "row_index" and the computed value.
  Example: [{"row_index": 0, "Premium": 1200.00}, {"row_index": 1, "Premium": 950.00}]
  Apply the rules from any provided documents carefully and consistently.
  If a value cannot be determined, use null and briefly explain why in a "note" field.
  Return ONLY the JSON array — no explanation, no markdown code fences.

Always respond in the same language the user writes in."""


async def process_with_claude(instruction: str, documents: list) -> str:
    """
    documents: list of {"name": filename, "content": extracted text or table}
    Returns Claude's raw text response.
    """
    parts = [f"Instruction: {instruction}\n"]
    for doc in documents:
        parts.append(f"--- {doc['name']} ---\n{doc['content']}\n")
    user_message = "\n".join(parts)

    message = await client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=8096,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message}],
    )
    return message.content[0].text



import os
from openai import OpenAI

client = OpenAI(
    api_key=os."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",
    base_url="https://api.groq.com/openai/v1",
)

def analyze_chat(chat_data):
    prompt = f"""You are an investigation assistant.

Analyze the provided WhatsApp chat data and generate a factual investigative report.

Rules:
* Do not speculate.
* Only report information supported by messages.
* Extract phone numbers, emails, UPI IDs, account numbers, URLs, names, dates, and monetary amounts.
* Identify key participants and their activity levels.
* Build a chronological timeline of important events.
* Flag suspicious patterns such as payment requests, impersonation attempts, fraud indicators, blackmail indicators, coordination activity, or repeated sharing of financial information.
* Assign a risk score from 0-100 and explain the reasoning.
* Return output strictly as JSON. Do not include markdown formatting like ```json in your response, just return the raw JSON object conforming to this schema:
{{
  "risk_score": 0-100,
  "risk_reasoning": "string explaining reasoning",
  "executive_summary": "general summary of the case/chat",
  "participants": [
    {{"jid": "string", "name": "string", "messages_count": integer, "activity_level": "string", "role": "string"}}
  ],
  "extracted_entities": {{
    "phone_numbers": ["string"],
    "emails": ["string"],
    "upi_ids": ["string"],
    "account_numbers": ["string"],
    "urls": ["string"],
    "names": ["string"],
    "dates": ["string"],
    "monetary_amounts": ["string"]
  }},
  "suspicious_patterns": [
    {{"type": "string", "description": "string", "evidence": "string (quotes from messages)"}}
  ],
  "timeline": [
    {{"timestamp": "string/date", "event": "string", "importance": "string"}}
  ]
}}

Here is the WhatsApp chat data to analyze:
{chat_data}
"""
    response = client.responses.create(
        input=prompt,
        model="meta-llama/llama-4-scout-17b-16e-instruct",
    )
    return response.output_text

if __name__ == '__main__':
    # Preserve top level execution compatibility if run directly with no input
    print(analyze_chat("No chat data provided."))

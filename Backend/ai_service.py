
import json
from dotenv import load_dotenv
from adaption import Adaption

load_dotenv()

client = Adaption()


def analyze_bug_with_ai(description, log_text):

    prompt = f"""
You are an expert software debugging assistant.

Analyze the following bug:

Bug description:
{description}

Error logs:
{log_text}

Return ONLY a valid JSON object with these fields:
{{
    "bug_title": "Short bug title",
    "summary": "Bug summary",
    "severity": "Low, Medium, High or Critical",
    "possible_cause": "Likely cause",
    "expected_behavior": "Expected behavior",
    "actual_behavior": "Actual behavior",
    "reproduction_steps": ["Step 1", "Step 2"],
    "test_code": "Suggested test code"
}}

Do not include Markdown or explanations outside JSON.
"""

    response = client.responses.create(
        model="qwen3.5-397b",
        input=prompt
    )

    result = response.output_text.strip()

    return json.loads(result)
